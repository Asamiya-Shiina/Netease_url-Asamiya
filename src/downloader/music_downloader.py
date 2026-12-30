"""网易云音乐下载器（适配 ffmpeg 写入元数据）

提供功能：
- 同步 / 异步下载（本地落盘 / 内存返回）
- 批量并发下载
- 进度查询
- 基于 ffmpeg 的元数据 + 封面写入（MP3/FLAC/M4A/MP4/OGG/Opus）

设计要点：
1. ffmpeg 路径懒加载：每次写入前重新检测，支持服务启动后中途安装
2. 显式 -f 指定输出格式 + 临时文件保留原扩展名在最后，双保险
3. MP4（杜比全景声 EAC3）单独分支，启用 +faststart
4. 扩展名优先使用 API 返回的 type 字段，URL/Content-Type 兜底
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiofiles
import aiohttp
import requests

from src.api.music_api import APIException, NeteaseAPI, load_cookies
from src.config import DOWNLOADS_DIR


# ============ 类型定义 ============

class AudioFormat(Enum):
    """音频格式枚举"""
    MP3 = "mp3"
    FLAC = "flac"
    M4A = "m4a"
    MP4 = "mp4"
    UNKNOWN = "unknown"


class QualityLevel(Enum):
    """音质等级枚举"""
    STANDARD = "standard"
    EXHIGH = "exhigh"
    LOSSLESS = "lossless"
    HIRES = "hires"
    SKY = "sky"
    JYEFFECT = "jyeffect"
    JYMASTER = "jymaster"
    VIVID = "vivid"
    DOLBY = "dolby"


@dataclass
class MusicInfo:
    """音乐信息数据类"""
    id: int
    name: str
    artists: str
    album: str
    pic_url: str
    duration: int
    track_number: int
    download_url: str
    file_type: str
    file_size: int
    quality: str
    lyric: str = ""
    tlyric: str = ""


@dataclass
class DownloadResult:
    """下载结果数据类"""
    success: bool
    file_path: Optional[str] = None
    file_size: int = 0
    error_message: str = ""
    music_info: Optional[MusicInfo] = None
    from_cache: bool = False
    sidecars: Dict[str, Any] = field(default_factory=dict)


class DownloadException(Exception):
    """下载异常类"""
    pass


# ============ 工具映射表 ============

# API 返回的 type -> 文件扩展名
API_TYPE_TO_EXT = {
    "mp3": ".mp3",
    "flac": ".flac",
    "m4a": ".m4a",
    "mp4": ".mp4",
    "ogg": ".ogg",
    "opus": ".opus",
}

# 文件扩展名 -> ffmpeg 输出 muxer 名称
EXT_TO_FFMPEG_FORMAT = {
    ".mp3": "mp3",
    ".flac": "flac",
    ".m4a": "mp4",
    ".mp4": "mp4",
    ".ogg": "ogg",
    ".opus": "opus",
}

# 支持元数据写入的扩展名
METADATA_FORMATS = {".mp3", ".flac", ".m4a", ".mp4", ".ogg", ".opus"}

# 单个命令行参数在 Linux 上上限约 128KiB，歌词超限时跳过歌词以免拖累其他元数据
MAX_LYRICS_BYTES = 64 * 1024

# 外挂封面：按响应 Content-Type 选择扩展名，限制最大体积
COVER_EXT_BY_CONTENT_TYPE = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
SIDECAR_COVER_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif")
MAX_COVER_BYTES = 10 * 1024 * 1024

# LRC 行：单个时间戳 + 文本，例如 [00:12.34]歌词
LRC_LINE_RE = re.compile(r'^(\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\])(.*)$')


def _lrc_timestamp_ms(minute: str, second: str, frac: Optional[str]) -> int:
    """把 LRC 时间戳转换为毫秒，用于原文与翻译对齐"""
    frac = frac or "0"
    if len(frac) == 1:
        ms = int(frac) * 100
    elif len(frac) == 2:
        ms = int(frac) * 10
    else:
        ms = int(frac[:3])
    return (int(minute) * 60 + int(second)) * 1000 + ms


def _build_lyrics_text(lyric: str, tlyric: str = "") -> str:
    """合并原文歌词与翻译歌词

    翻译行按时间戳匹配原文行，并以相同时间戳另起一行输出（原文一行、译文一行）；
    无法匹配的翻译不写入，避免破坏 LRC 结构。没有原文歌词时返回空字符串。
    """
    lyric = (lyric or "").strip()
    if not lyric:
        return ""
    tlyric = (tlyric or "").strip()
    if not tlyric:
        return lyric

    translations: Dict[int, str] = {}
    for line in tlyric.splitlines():
        match = LRC_LINE_RE.match(line.strip())
        if not match:
            continue
        text = match.group(5).strip()
        if not text or set(text) <= {"/"}:
            continue
        ts = _lrc_timestamp_ms(match.group(2), match.group(3), match.group(4))
        translations.setdefault(ts, text)

    if not translations:
        return lyric

    merged_lines: List[str] = []
    for line in lyric.splitlines():
        match = LRC_LINE_RE.match(line.strip())
        if not match:
            merged_lines.append(line)
            continue
        ts = _lrc_timestamp_ms(match.group(2), match.group(3), match.group(4))
        translation = translations.get(ts)
        if translation:
            merged_lines.append(f"{match.group(1)}{match.group(5).rstrip()}")
            merged_lines.append(f"{match.group(1)}{translation}")
        else:
            merged_lines.append(line)
    return "\n".join(merged_lines)


# ============ 核心实现 ============

class MusicDownloader:
    """网易云音乐下载器

    用法:
        downloader = MusicDownloader()
        result = downloader.download_music_file(music_id, quality="lossless")
    """

    def __init__(
        self,
        download_dir: str = str(DOWNLOADS_DIR),
        max_concurrent: int = 3,
        ffmpeg_path: Optional[str] = None,
    ):
        """
        Args:
            download_dir: 下载目录
            max_concurrent: 最大并发下载数
            ffmpeg_path: ffmpeg 可执行文件路径，为 None 时启动时检测一次
        """
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.max_concurrent = max_concurrent

        self.api = NeteaseAPI()

        # ffmpeg 路径缓存：启动时检测一次，写入时还会再懒加载一次
        self.ffmpeg_path = ffmpeg_path or shutil.which("ffmpeg")
        if not self.ffmpeg_path:
            print("警告: 未检测到 ffmpeg，写入元数据功能将不可用")

    # ----------- 工具方法 -----------

    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名非法字符"""
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = filename.strip(' .')
        if len(filename) > 200:
            filename = filename[:200]
        return filename or "unknown"

    def _determine_file_extension(
        self,
        url: str,
        content_type: str = "",
        api_type: str = "",
    ) -> str:
        """确定文件扩展名

        优先级: API 返回的 type > URL 后缀 > HTTP Content-Type > 默认 mp3
        """
        api_type = (api_type or "").lower()
        if api_type in API_TYPE_TO_EXT:
            return API_TYPE_TO_EXT[api_type]

        url_lower = url.lower()
        if ".flac" in url_lower:
            return ".flac"
        if ".mp3" in url_lower:
            return ".mp3"
        if ".m4a" in url_lower or ".mp4" in url_lower:
            return ".m4a"

        content_type = (content_type or "").lower()
        if "flac" in content_type:
            return ".flac"
        if "mpeg" in content_type or "mp3" in content_type:
            return ".mp3"
        if "mp4" in content_type or "m4a" in content_type:
            return ".m4a"

        return ".mp3"

    def _resolve_ffmpeg(self) -> Optional[str]:
        """懒加载解析 ffmpeg 路径

        每次写入前调用一次：若启动时未检测到，但中途已安装，下一次就能用。
        """
        if self.ffmpeg_path:
            return self.ffmpeg_path
        path = shutil.which("ffmpeg")
        if path:
            self.ffmpeg_path = path  # 回写缓存
        return path

    # ----------- 信息获取 -----------

    def get_music_info(self, music_id: int, quality: str = "standard") -> MusicInfo:
        """获取音乐详细信息（同步）"""
        try:
            cookies = load_cookies()

            url_result = self.api.get_song_url(music_id, quality, cookies)
            print(url_result)
            if not url_result.get("data") or not url_result["data"]:
                raise DownloadException(f"无法获取音乐ID {music_id} 的播放链接")

            song_data = url_result["data"][0]
            download_url = song_data.get("url", "")
            if not download_url:
                raise DownloadException(f"音乐ID {music_id} 无可用的下载链接")

            detail_result = self.api.get_song_detail(music_id)
            if not detail_result.get("songs") or not detail_result["songs"]:
                raise DownloadException(f"无法获取音乐ID {music_id} 的详细信息")

            song_detail = detail_result["songs"][0]

            lyric_result = self.api.get_lyric(music_id, cookies)
            lyric = lyric_result.get("lrc", {}).get("lyric", "") if lyric_result else ""
            tlyric = lyric_result.get("tlyric", {}).get("lyric", "") if lyric_result else ""

            artists = "/".join(a["name"] for a in song_detail.get("ar", []))

            return MusicInfo(
                id=music_id,
                name=song_detail.get("name", "未知歌曲"),
                artists=artists or "未知艺术家",
                album=song_detail.get("al", {}).get("name", "未知专辑"),
                pic_url=song_detail.get("al", {}).get("picUrl", ""),
                duration=song_detail.get("dt", 0) // 1000,
                track_number=song_detail.get("no", 0),
                download_url=download_url,
                file_type=song_data.get("type", "mp3").lower(),
                file_size=song_data.get("size", 0),
                quality=quality,
                lyric=lyric,
                tlyric=tlyric,
            )

        except APIException as e:
            raise DownloadException(f"API调用失败: {e}")
        except Exception as e:
            raise DownloadException(f"获取音乐信息时发生错误: {e}")

    # ----------- 文件路径 -----------

    def _build_file_path(self, music_info: MusicInfo) -> Path:
        """根据 MusicInfo 生成下载文件路径

        文件名包含音质，避免不同音质共用同一路径导致缓存串用。
        """
        quality_tag = f" [{music_info.quality}]"
        max_base_len = 200 - len(quality_tag)
        base = self._sanitize_filename(f"{music_info.artists} - {music_info.name}")
        if len(base) > max_base_len:
            base = base[:max_base_len].rstrip(" .") or "unknown"
        filename = self._sanitize_filename(f"{base}{quality_tag}")
        ext = self._determine_file_extension(
            music_info.download_url,
            api_type=music_info.file_type,
        )
        return self.download_dir / f"{filename}{ext}"

    # ----------- 外挂歌词 / 封面 -----------

    def _find_existing_cover(self, audio_path: Path) -> Optional[Path]:
        for suffix in SIDECAR_COVER_SUFFIXES:
            candidate = audio_path.with_suffix(suffix)
            if candidate.exists():
                return candidate
        return None

    def generate_sidecars(self, music_info: MusicInfo, audio_path: Path) -> Dict[str, Any]:
        """生成与音频同名的外挂歌词 (.lrc) 和封面图片

        已存在的外挂文件直接复用；失败不会抛出异常，而是记录在结果中。
        """
        result: Dict[str, Any] = {}

        # 歌词
        lyrics_path = audio_path.with_suffix(".lrc")
        if lyrics_path.exists():
            result["lyrics"] = {
                "filename": lyrics_path.name,
                "path": str(lyrics_path),
                "created": False,
            }
        else:
            lyrics_text = _build_lyrics_text(music_info.lyric, music_info.tlyric)
            if not lyrics_text:
                result["lyrics"] = {"error": "无可用歌词"}
            else:
                tmp_name: Optional[str] = None
                try:
                    fd, tmp_name = tempfile.mkstemp(dir=str(self.download_dir), suffix=".lrc")
                    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                        f.write(lyrics_text)
                    os.replace(tmp_name, lyrics_path)
                    result["lyrics"] = {
                        "filename": lyrics_path.name,
                        "path": str(lyrics_path),
                        "created": True,
                    }
                except Exception as e:
                    if tmp_name:
                        try:
                            os.unlink(tmp_name)
                        except OSError:
                            pass
                    result["lyrics"] = {"error": f"写入歌词失败: {e}"}

        # 封面
        existing_cover = self._find_existing_cover(audio_path)
        if existing_cover is not None:
            result["cover"] = {
                "filename": existing_cover.name,
                "path": str(existing_cover),
                "created": False,
            }
        elif not music_info.pic_url:
            result["cover"] = {"error": "无可用封面"}
        else:
            tmp_name = None
            try:
                resp = requests.get(music_info.pic_url, timeout=10, stream=True)
                resp.raise_for_status()
                content_type = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                ext = COVER_EXT_BY_CONTENT_TYPE.get(content_type, ".jpg")
                data = bytearray()
                for chunk in resp.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    data.extend(chunk)
                    if len(data) > MAX_COVER_BYTES:
                        raise ValueError("封面文件超过大小限制")
                if not data:
                    raise ValueError("封面内容为空")
                cover_path = audio_path.with_suffix(ext)
                fd, tmp_name = tempfile.mkstemp(dir=str(self.download_dir), suffix=ext)
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                os.replace(tmp_name, cover_path)
                result["cover"] = {
                    "filename": cover_path.name,
                    "path": str(cover_path),
                    "created": True,
                }
            except Exception as e:
                if tmp_name:
                    try:
                        os.unlink(tmp_name)
                    except OSError:
                        pass
                result["cover"] = {"error": f"获取封面失败: {e}"}

        return result

    # ----------- 下载（同步） -----------

    def download_music_file(
        self,
        music_id: int,
        quality: str = "standard",
        include_sidecars: bool = False,
    ) -> DownloadResult:
        """同步下载音乐到本地"""
        try:
            music_info = self.get_music_info(music_id, quality)
            file_path = self._build_file_path(music_info)

            # 已存在（同一音质）则直接返回缓存
            if file_path.exists():
                sidecars = self.generate_sidecars(music_info, file_path) if include_sidecars else {}
                return DownloadResult(
                    success=True,
                    file_path=str(file_path),
                    file_size=file_path.stat().st_size,
                    music_info=music_info,
                    from_cache=True,
                    sidecars=sidecars,
                )

            # 流式下载到临时文件，完成后原子替换，避免中断产生半成品被当作缓存
            response = requests.get(music_info.download_url, stream=True, timeout=30)
            response.raise_for_status()
            fd, tmp_name = tempfile.mkstemp(dir=str(self.download_dir), suffix=file_path.suffix)
            os.close(fd)
            try:
                with open(tmp_name, "wb") as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                os.replace(tmp_name, file_path)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise

            # 写入元数据（失败不影响主流程）
            self._write_metadata_with_ffmpeg(file_path, music_info)

            sidecars = self.generate_sidecars(music_info, file_path) if include_sidecars else {}
            return DownloadResult(
                success=True,
                file_path=str(file_path),
                file_size=file_path.stat().st_size,
                music_info=music_info,
                sidecars=sidecars,
            )

        except DownloadException:
            raise
        except requests.RequestException as e:
            return DownloadResult(success=False, error_message=f"下载请求失败: {e}")
        except Exception as e:
            return DownloadResult(success=False, error_message=f"下载过程中发生错误: {e}")

    # ----------- 下载（异步） -----------

    async def download_music_file_async(
        self,
        music_id: int,
        quality: str = "standard",
    ) -> DownloadResult:
        """异步下载音乐到本地"""
        try:
            music_info = self.get_music_info(music_id, quality)
            file_path = self._build_file_path(music_info)

            if file_path.exists():
                return DownloadResult(
                    success=True,
                    file_path=str(file_path),
                    file_size=file_path.stat().st_size,
                    music_info=music_info,
                    from_cache=True,
                )

            async with aiohttp.ClientSession() as session:
                async with session.get(music_info.download_url) as resp:
                    resp.raise_for_status()
                    fd, tmp_name = tempfile.mkstemp(dir=str(self.download_dir), suffix=file_path.suffix)
                    os.close(fd)
                    try:
                        async with aiofiles.open(tmp_name, "wb") as f:
                            async for chunk in resp.content.iter_chunked(8192):
                                await f.write(chunk)
                        os.replace(tmp_name, file_path)
                    except Exception:
                        try:
                            os.unlink(tmp_name)
                        except OSError:
                            pass
                        raise

            self._write_metadata_with_ffmpeg(file_path, music_info)

            return DownloadResult(
                success=True,
                file_path=str(file_path),
                file_size=file_path.stat().st_size,
                music_info=music_info,
            )

        except DownloadException:
            raise
        except aiohttp.ClientError as e:
            return DownloadResult(success=False, error_message=f"异步下载请求失败: {e}")
        except Exception as e:
            return DownloadResult(success=False, error_message=f"异步下载过程中发生错误: {e}")

    # ----------- 下载到内存 -----------

    def download_music_to_memory(
        self,
        music_id: int,
        quality: str = "standard",
    ) -> Tuple[bool, BytesIO, MusicInfo]:
        """下载音乐到内存"""
        try:
            music_info = self.get_music_info(music_id, quality)
            resp = requests.get(music_info.download_url, timeout=30)
            resp.raise_for_status()
            return True, BytesIO(resp.content), music_info

        except DownloadException:
            raise
        except requests.RequestException as e:
            raise DownloadException(f"下载到内存失败: {e}")
        except Exception as e:
            raise DownloadException(f"内存下载过程中发生错误: {e}")

    # ----------- 批量下载 -----------

    async def download_batch_async(
        self,
        music_ids: List[int],
        quality: str = "standard",
    ) -> List[DownloadResult]:
        """批量并发下载"""
        semaphore = asyncio.Semaphore(self.max_concurrent)

        async def _one(music_id: int) -> DownloadResult:
            async with semaphore:
                return await self.download_music_file_async(music_id, quality)

        tasks = [_one(mid) for mid in music_ids]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        processed: List[DownloadResult] = []
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                processed.append(DownloadResult(
                    success=False,
                    error_message=f"下载音乐ID {music_ids[i]} 时发生异常: {r}",
                ))
            else:
                processed.append(r)
        return processed

    # ----------- 进度查询 -----------

    def get_download_progress(
        self,
        music_id: int,
        quality: str = "standard",
    ) -> Dict[str, Any]:
        """查询下载进度"""
        try:
            music_info = self.get_music_info(music_id, quality)
            file_path = self._build_file_path(music_info)

            if file_path.exists():
                current_size = file_path.stat().st_size
                progress = (
                    current_size / music_info.file_size * 100
                    if music_info.file_size > 0
                    else 0
                )
                return {
                    "music_id": music_id,
                    "filename": file_path.name,
                    "total_size": music_info.file_size,
                    "current_size": current_size,
                    "progress": min(progress, 100),
                    "completed": current_size >= music_info.file_size,
                }

            return {
                "music_id": music_id,
                "filename": file_path.name,
                "total_size": music_info.file_size,
                "current_size": 0,
                "progress": 0,
                "completed": False,
            }

        except Exception as e:
            return {
                "music_id": music_id,
                "error": str(e),
                "progress": 0,
                "completed": False,
            }

    # ============ ffmpeg 元数据写入（核心） ============

    def _write_metadata_with_ffmpeg(
        self,
        file_path: Path,
        music_info: MusicInfo,
    ) -> bool:
        """使用 ffmpeg 写入音频元数据

        处理: title/artist/album/track/lyrics + 封面（如果是 mp3/flac/m4a/mp4）

        Returns:
            是否写入成功（失败不影响主流程）
        """
        ffmpeg_path = self._resolve_ffmpeg()
        if not ffmpeg_path:
            print("跳过元数据写入: ffmpeg 不可用")
            return False

        file_ext = file_path.suffix.lower()
        if file_ext not in METADATA_FORMATS:
            print(f"跳过元数据写入: 不支持的格式 {file_ext}")
            return False

        if not file_path.exists():
            print(f"跳过元数据写入: 文件不存在 {file_path}")
            return False

        # 临时输出文件：保留原扩展名在最后，便于 ffmpeg 识别 muxer
        # 例: 艾辰 - 错位时空.tagging.flac
        tmp_output = file_path.with_name(
            file_path.stem + ".tagging" + file_path.suffix
        )
        # 临时封面文件
        cover_tmp: Optional[str] = None

        try:
            # 下载封面到临时文件
            if music_info.pic_url:
                try:
                    pic_resp = requests.get(music_info.pic_url, timeout=10)
                    pic_resp.raise_for_status()
                    fd, cover_tmp = tempfile.mkstemp(suffix=".jpg", dir=str(self.download_dir))
                    os.close(fd)
                    with open(cover_tmp, "wb") as cf:
                        cf.write(pic_resp.content)
                except Exception as e:
                    print(f"封面下载失败，跳过封面写入: {e}")
                    cover_tmp = None

            # 构造 ffmpeg 命令
            # 顺序: global opts -> -i input1 -> -i input2 -> metadata -> mapping -> -f format -> output
            output_format = EXT_TO_FFMPEG_FORMAT.get(file_ext, "")
            cmd: List[str] = [
                ffmpeg_path, "-y", "-loglevel", "error",
                "-i", str(file_path),
            ]
            if cover_tmp:
                cmd += ["-i", cover_tmp]

            # 通用元数据
            meta = {
                "title": music_info.name,
                "artist": music_info.artists,
                "album": music_info.album,
                "album_artist": music_info.artists,
                "comment": "Downloaded from Netease Cloud Music",
            }
            if music_info.track_number > 0:
                meta["track"] = str(music_info.track_number)
                meta["tracktotal"] = str(music_info.track_number)
            lyrics_text = _build_lyrics_text(music_info.lyric, music_info.tlyric)
            written_lyrics = ""
            if lyrics_text:
                lyrics_bytes = len(lyrics_text.encode("utf-8"))
                if lyrics_bytes <= MAX_LYRICS_BYTES:
                    meta["lyrics"] = lyrics_text
                    written_lyrics = lyrics_text
                else:
                    print(f"跳过歌词写入: 歌词过长 ({lyrics_bytes} 字节)")
            for k, v in meta.items():
                if v:
                    cmd += ["-metadata", f"{k}={v}"]

            # 各格式的 mapping / 编码选项
            cmd += self._build_format_args(file_ext, has_cover=bool(cover_tmp))

            # -f 必须放在所有 -i 之后（作为 output option）才生效
            if output_format:
                cmd += ["-f", output_format]
            cmd.append(str(tmp_output))

            # 执行
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                encoding="utf-8",
                errors="ignore",
            )

            if result.returncode == 0 and tmp_output.exists():
                # ffmpeg 6.x 会把 MP3 的 lyrics 写成 TXXX:USLT，这里补一个标准 USLT 帧
                if written_lyrics and file_ext == ".mp3":
                    self._write_mp3_uslt_tag(tmp_output, written_lyrics)
                # 原子替换原文件
                shutil.move(str(tmp_output), str(file_path))
                return True

            print(
                f"ffmpeg 写入元数据失败: "
                f"{(result.stderr or result.stdout or '').strip()}"
            )
            return False

        except subprocess.TimeoutExpired:
            print("ffmpeg 执行超时")
            return False
        except FileNotFoundError:
            print(f"ffmpeg 可执行文件未找到: {ffmpeg_path}")
            return False
        except Exception as e:
            print(f"ffmpeg 写入元数据异常: {e}")
            return False
        finally:
            # 清理封面临时文件
            if cover_tmp and os.path.exists(cover_tmp):
                try:
                    os.unlink(cover_tmp)
                except OSError:
                    pass
            # 清理可能残留的临时输出
            if tmp_output.exists():
                try:
                    tmp_output.unlink()
                except OSError:
                    pass

    def _write_mp3_uslt_tag(self, file_path: Path, lyrics: str) -> bool:
        """把歌词写入标准 ID3v2 USLT 帧

        ffmpeg 6.x 对 MP3 的 -metadata lyrics 只会写成 TXXX（描述为 USLT）自定义帧，
        很多播放器只识别标准 USLT 帧，因此这里用 mutagen 转换。
        """
        try:
            from mutagen.id3 import ID3, USLT, TXXX, ID3NoHeaderError
        except ImportError:
            print("跳过标准歌词帧写入: 未安装 mutagen")
            return False
        try:
            try:
                tags = ID3(str(file_path))
            except ID3NoHeaderError:
                tags = ID3()
            for key in list(tags.keys()):
                frame = tags.get(key)
                if isinstance(frame, TXXX) and frame.desc.upper() in ("USLT", "LYRICS"):
                    tags.delall(key)
                elif isinstance(frame, USLT):
                    tags.delall(key)
            tags.add(USLT(encoding=1, lang="eng", desc="", text=lyrics))
            tags.save(str(file_path), v2_version=3)
            return True
        except Exception as e:
            print(f"写入标准歌词帧失败: {e}")
            return False

    def _build_format_args(self, file_ext: str, has_cover: bool) -> List[str]:
        """根据文件格式构造 mapping / 编码参数"""
        if file_ext == ".mp3":
            # MP3: 封面通过 ID3v2 APIC 帧写入
            if has_cover:
                return [
                    "-map", "0:a", "-map", "1:v",
                    "-c:a", "copy", "-c:v", "copy",
                    "-id3v2_version", "3",
                    "-metadata:s:v", "title=Album cover",
                    "-metadata:s:v", "comment=Cover (front)",
                ]
            return ["-map", "0:a", "-c:a", "copy", "-id3v2_version", "3"]

        if file_ext == ".flac":
            # FLAC: 原生支持封面
            if has_cover:
                return [
                    "-map", "0", "-map", "1",
                    "-c", "copy",
                    "-disposition:v:0", "attached_pic",
                ]
            return ["-map", "0", "-c", "copy"]

        if file_ext == ".m4a":
            # M4A: AAC 音频 + mp4 容器
            if has_cover:
                return [
                    "-map", "0:a", "-map", "1:v",
                    "-c", "copy",
                    "-disposition:v:0", "attached_pic",
                    "-metadata:s:v", "title=Album cover",
                    "-metadata:s:v", "comment=Cover (front)",
                ]
            return ["-map", "0:a", "-c:a", "copy"]

        if file_ext == ".mp4":
            # MP4 (杜比全景声 EAC3 / 其它 mp4 容器音频)
            # 杜比文件通常无视频流，封面作为 video stream 注入；+faststart 让 moov 在文件头
            if has_cover:
                return [
                    "-map", "0", "-map", "1:v",
                    "-c", "copy",
                    "-disposition:v:0", "attached_pic",
                    "-metadata:s:v", "title=Album cover",
                    "-metadata:s:v", "comment=Cover (front)",
                    "-movflags", "+faststart",
                ]
            return ["-map", "0", "-c", "copy", "-movflags", "+faststart"]

        if file_ext in (".ogg", ".opus"):
            # Ogg/Opus 容器不支持把封面作为 attached_pic 写入，跳过封面以保证歌词等元数据能写入
            return ["-map", "0:a", "-c:a", "copy"]

        # 默认
        if has_cover:
            return ["-map", "0:a", "-map", "1:v", "-c", "copy"]
        return ["-map", "0:a", "-c:a", "copy"]


# ============ CLI 入口 ============

if __name__ == "__main__":
    import sys
    from dataclasses import asdict

    downloader = MusicDownloader()

    # 无参数：打印模块信息
    if len(sys.argv) < 2:
        print("网易云音乐下载器")
        print(f"ffmpeg 路径: {downloader.ffmpeg_path or '未找到'}")
        print("支持的音质: standard / exhigh / lossless / hires / sky / jyeffect / jymaster / vivid / dolby")
        print("支持的功能: 同步/异步/批量下载、内存下载、进度查询、ffmpeg 元数据写入")
        print()
        print("用法:")
        print("  python -m src.downloader.music_downloader <music_id> [quality]            # 仅打印信息")
        print("  python -m src.downloader.music_downloader <music_id> [quality] --download # 打印并下载")
        print()
        print("示例:")
        print("  python -m src.downloader.music_downloader 123456")
        print("  python -m src.downloader.music_downloader 123456 lossless")
        print("  python -m src.downloader.music_downloader 123456 hires --download")
        sys.exit(0)

    # 解析参数
    try:
        music_id = int(sys.argv[1])
    except ValueError:
        print(f"错误: music_id 必须是整数，收到: {sys.argv[1]!r}")
        sys.exit(1)

    quality = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "lossless"
    do_download = "--download" in sys.argv

    # 打印音乐信息
    try:
        info = downloader.get_music_info(music_id, quality)
    except DownloadException as e:
        print(f"获取音乐信息失败: {e}")
        sys.exit(1)

    print()
    print("=" * 70)
    print(f"音乐信息  (ID={info.id}, quality={info.quality})")
    print("=" * 70)

    info_dict = asdict(info)
    for key, value in info_dict.items():
        # 歌词太长，只显示行数
        if key in ("lyric", "tlyric"):
            lines = [ln for ln in (value or "").splitlines() if ln.strip()]
            preview = " | ".join(lines[:2])[:80] if lines else "(空)"
            print(f"  {key:<14}: {len(lines)} 行  预览: {preview}{'...' if len(lines) > 2 else ''}")
            continue
        # URL 类字段：完整展示（如果终端窄可换行）
        if key in ("download_url", "pic_url"):
            print(f"  {key:<14}: {value}")
            continue
        print(f"  {key:<14}: {value}")

    print("=" * 70)

    # 可选：触发下载
    if do_download:
        print()
        print("开始下载...")
        result = downloader.download_music_file(music_id, quality)
        if result.success:
            print(f"下载完成: {result.file_path}  ({result.file_size} 字节)")
        else:
            print(f"下载失败: {result.error_message}")
            sys.exit(1)
