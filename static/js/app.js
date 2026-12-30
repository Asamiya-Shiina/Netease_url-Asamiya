
        $(document).ready(function() {
            function lrctrim(lyrics) {
                const lines = lyrics.split('\n');
                const data = [];

                lines.forEach((line, index) => {
                    const matches = line.match(/\[(\d{2}):(\d{2}[\.:]?\d*)]/);
                    if (matches) {
                        const minutes = parseInt(matches[1], 10);
                        const seconds = parseFloat(matches[2].replace('.', ':')) || 0;
                        const timestamp = minutes * 60000 + seconds * 1000;

                        let text = line.replace(/\[\d{2}:\d{2}[\.:]?\d*\]/g, '').trim();
                        text = text.replace(/\s\s+/g, ' '); // Replace multiple spaces with a single space

                        data.push([timestamp, index, text]);
                    }
                });

                data.sort((a, b) => a[0] - b[0]);

                return data;
            }

            function lrctran(lyric, tlyric) {
                lyric = lrctrim(lyric);
                tlyric = lrctrim(tlyric);

                let len1 = lyric.length;
                let len2 = tlyric.length;
                let result = "";

                for (let i = 0, j = 0; i < len1 && j < len2; i++) {
                    while (lyric[i][0] > tlyric[j][0] && j + 1 < len2) {
                        j++;
                    }

                    if (lyric[i][0] === tlyric[j][0]) {
                        tlyric[j][2] = tlyric[j][2].replace('/', '');
                        if (tlyric[j][2]) {
                            lyric[i][2] += ` (翻译：${tlyric[j][2]})`;
                        }
                        j++;
                    }
                }

                for (let i = 0; i < len1; i++) {
                    let t = lyric[i][0];
                    result += `[${String(Math.floor(t / 60000)).padStart(2, '0')}:${String(Math.floor((t % 60000) / 1000)).padStart(2, '0')}.${String(t % 1000).padStart(3, '0')}]${lyric[i][2]}\n`;
                }

                return result;
            }

            function extractLinks(text) {
                var regex = /https?:\/\/\S+/g;
                var matches = text.match(regex);
                if (matches) {
                    return matches[0];
                } else {
                    return '';
                }
            }
    
            function checkValidLink(link) {
                if (link.indexOf("http") === -1 || 
                    (link.indexOf("music.163.com") === -1 && link.indexOf("163cn.tv") === -1)) {
                    return false;
                }
                return true;
            }
    
            function extractAndCheckId(text) {
                var link = extractLinks(text);
                if (checkValidLink(link)) {
                    return link;
                } else {
                    var idRegex = /\b\d+\b/g;
                    var ids = text.match(idRegex);
                    if (ids && ids.length > 0) {
                        return ids[0];
                    }
                    return '';
                }
            }

            const ACTION_LABELS = {
                '#parse-btn': '解析',
                '#playlist-btn': '解析歌单',
                '#album-btn': '解析专辑',
                '#download-btn': '下载音乐'
            };

            function setActionBusy(buttonSelector, progressSelector, busy, busyText) {
                const $btn = $(buttonSelector);
                if (busy) {
                    $btn.prop('disabled', true).text(busyText);
                    $(progressSelector).removeClass('d-none');
                } else {
                    $btn.prop('disabled', false).text(ACTION_LABELS[buttonSelector] || $btn.text());
                    $(progressSelector).addClass('d-none');
                }
            }

            // 切换功能区
            $('#mode-select').on('change', function() {
                if ($(this).val() === 'search') {
                    $('#search-area').removeClass('is-hidden');
                    $('#parse-area').addClass('is-hidden');
                    $('#playlist-area').addClass('is-hidden');
                    $('#album-area').addClass('is-hidden');
                    $('#download-area').addClass('is-hidden');
                    $('#song-info').addClass('d-none');
                    $('#playlist-result').addClass('d-none');
                    $('#album-result').addClass('d-none');
                } else if ($(this).val() === 'parse') {
                    $('#search-area').addClass('is-hidden');
                    $('#parse-area').removeClass('is-hidden');
                    $('#playlist-area').addClass('is-hidden');
                    $('#album-area').addClass('is-hidden');
                    $('#download-area').addClass('is-hidden');
                    $('#search-result').addClass('d-none');
                    $('#playlist-result').addClass('d-none');
                    $('#album-result').addClass('d-none');
                } else if ($(this).val() === 'playlist') {
                    $('#search-area').addClass('is-hidden');
                    $('#parse-area').addClass('is-hidden');
                    $('#playlist-area').removeClass('is-hidden');
                    $('#album-area').addClass('is-hidden');
                    $('#download-area').addClass('is-hidden');
                    $('#search-result').addClass('d-none');
                    $('#song-info').addClass('d-none');
                    $('#album-result').addClass('d-none');
                } else if ($(this).val() === 'album') {
                    $('#search-area').addClass('is-hidden');
                    $('#parse-area').addClass('is-hidden');
                    $('#playlist-area').addClass('is-hidden');
                    $('#album-area').removeClass('is-hidden');
                    $('#download-area').addClass('is-hidden');
                    $('#search-result').addClass('d-none');
                    $('#song-info').addClass('d-none');
                    $('#playlist-result').addClass('d-none');
                    $('#album-result').addClass('d-none');
                } else if ($(this).val() === 'download') {
                    $('#search-area').addClass('is-hidden');
                    $('#parse-area').addClass('is-hidden');
                    $('#playlist-area').addClass('is-hidden');
                    $('#album-area').addClass('is-hidden');
                    $('#download-area').removeClass('is-hidden');
                    $('#search-result').addClass('d-none');
                    $('#song-info').addClass('d-none');
                    $('#playlist-result').addClass('d-none');
                    $('#album-result').addClass('d-none');
                } else {
                    $('#album-area').addClass('is-hidden');
                    $('#download-area').addClass('is-hidden');
                    $('#album-result').addClass('d-none');
                }
            });

            // 搜索功能
            $('#search-btn').on('click', function() {
                const keywords = $('#search_keywords').val();
                const limit = $('#search_limit').val();
                if (!keywords) {
                    alert('请输入搜索关键词');
                    return;
                }
                $.ajax({
                    url: '/Search',
                    method: 'POST',
                    data: { keyword: keywords, limit: limit },
                    dataType: 'json',
                    success: function(data) {
                        if (data.status === 200) {
                            $('#search-list').empty();
                            data.data.forEach(function(song) {
                                const item = `<li class="list-group-item d-flex justify-content-between align-items-center">
                                    <div class="list-main">
                                        <img src="${song.picUrl}" alt="cover" class="search-cover">
                                        <strong class='song-title'>${song.name}</strong> - <span>${song.artists}</span> <span class="text-muted">[${song.album}]</span>
                                    </div>
                                    <div class="list-actions">
                                        <button class="btn btn-sm btn-outline-primary select-song me-2" data-id="${song.id}" data-name="${song.name}">解析</button>
                                        <button class="btn btn-sm btn-success download-song" data-id="${song.id}" data-name="${song.name}">下载</button>
                                    </div>
                                </li>`;
                                $('#search-list').append(item);
                            });
                            $('#search-result').removeClass('d-none');
                        } else {
                            $('#search-list').html('<li class="list-group-item">未找到相关歌曲</li>');
                            $('#search-result').removeClass('d-none');
                        }
                    },
                    error: function() {
                        $('#search-list').html('<li class="list-group-item">搜索失败，请重试</li>');
                        $('#search-result').removeClass('d-none');
                    }
                });
            });

            // 搜索结果点击解析
            $(document).on('click', '.select-song', function() {
                const songId = $(this).data('id');
                $('#song_ids').val(songId);
                $('#mode-select').val('parse').trigger('change');
                $('html,body').animate({scrollTop: $('#main-form').offset().top}, 300);
            });

            // 单曲解析
            $('#parse-btn').on('click', function() {
                if ($(this).prop('disabled')) return;
                const songIds = $('#song_ids').val();
                const level = $('#level').val();
                if (!songIds) {
                    alert('请输入歌曲ID或URL');
                    return;
                }
                setActionBusy('#parse-btn', '#parse-progress', true, '解析中...');
                $.ajax({
                    url: '/Song_V1',
                    method: 'POST',
                    data: { url: songIds, level: level, type: 'json' },
                    dataType: 'json',
                    timeout: 90000
                }).done(function(data) {
                    if (data.status === 200) {
                        $('#song_name').text(data.data.name);
                        $('#artist_names').text(data.data.ar_name);
                        $('#song_alname').text(data.data.al_name);
                        $('#song_level').text(data.data.level);
                        $('#song_size').text(data.data.size);
                        let processedLyrics = data.data.lyric;
                        if (data.data.tlyric) {
                            processedLyrics = lrctran(data.data.lyric, data.data.tlyric);
                        }
                        $('#lyric').html(processedLyrics.replace(/\n/g, '<br>'));
                        $('#song_url').attr('href', data.data.url).text('点击下载');
                        $('#song-info').removeClass('d-none');
                        $('#show-big-pic').data('pic', data.data.pic);
                        new APlayer({
                            container: document.getElementById('aplayer'),
                            lrcType: 1,
                            audio: [{
                                name: data.data.name,
                                artist: data.data.ar_name,
                                url: data.data.url,
                                cover: data.data.pic,
                                lrc: processedLyrics
                            }]
                        });
                    } else {
                        alert((data && data.data && data.data.msg) || '解析失败，请重试');
                    }
                }).fail(function(xhr, status) {
                    alert(status === 'timeout' ? '解析超时，请稍后重试' : '解析失败，请检查网络后重试');
                }).always(function() {
                    setActionBusy('#parse-btn', '#parse-progress', false);
                });
            });

            // 显示大图按钮事件
            $(document).on('click', '#show-big-pic', function() {
                var picUrl = $(this).data('pic');
                $('#big-pic-img').attr('src', picUrl);
                var modal = new bootstrap.Modal(document.getElementById('bigPicModal'));
                modal.show();
            });

            // 歌单解析
            $('#playlist-btn').on('click', function() {
                if ($(this).prop('disabled')) return;
                let pid = $('#playlist_id').val().trim();
                if (!pid) {
                    alert('请输入歌单ID或链接');
                    return;
                }
                // 支持直接粘贴歌单链接
                const idMatch = pid.match(/playlist\?id=(\d+)/);
                if (idMatch) pid = idMatch[1];
                setActionBusy('#playlist-btn', '#playlist-progress', true, '解析中...');
                $.ajax({
                    url: '/Playlist',
                    method: 'GET',
                    data: { id: pid },
                    dataType: 'json',
                    timeout: 90000
                }).done(function(data) {
                    if (data.status === 200) {
                        const pl = data.data.playlist;
                        $('#playlist-cover').attr('src', pl.coverImgUrl);
                        $('#playlist-name').text(pl.name);
                        $('#playlist-creator').text('by ' + pl.creator);
                        $('#playlist-desc').text(pl.description || '');
                        $('#playlist-count').text(pl.trackCount);
                        $('#playlist-tracks').empty();
                        pl.tracks.forEach(function(song, idx) {
                            const item = `<li class="list-group-item d-flex justify-content-between align-items-center">
                                <div class="list-main">
                                    <img src="${song.picUrl}" alt="cover" class="track-cover">
                                    <strong class="playlist-title">${idx+1}. ${song.name}</strong> - <span>${song.artists}</span> <span class="text-muted">[${song.album}]</span>
                                </div>
                                <div class="list-actions">
                                    <button class="btn btn-sm btn-outline-primary select-song me-2" data-id="${song.id}" data-name="${song.name}">解析</button>
                                    <button class="btn btn-sm btn-success download-song" data-id="${song.id}" data-name="${song.name}">下载</button>
                                </div>
                            </li>`;
                            $('#playlist-tracks').append(item);
                        });
                        $('#playlist-result').removeClass('d-none');
                    } else {
                        $('#playlist-result').removeClass('d-none');
                        $('#playlist-tracks').html('<li class="list-group-item">歌单解析失败：' + ((data && data.data && data.data.msg) || '未知错误') + '</li>');
                    }
                }).fail(function(xhr, status) {
                    alert(status === 'timeout' ? '解析歌单超时，请稍后重试' : '解析歌单失败，请检查网络后重试');
                }).always(function() {
                    setActionBusy('#playlist-btn', '#playlist-progress', false);
                });
            });

            // 专辑解析
            $(document).on('click', '#album-btn', function() {
                if ($(this).prop('disabled')) return;
                let aid = $('#album_id').val().trim();
                if (!aid) {
                    alert('请输入专辑ID或链接');
                    return;
                }
                // 支持直接粘贴专辑链接
                const idMatch = aid.match(/album\?id=(\d+)/);
                if (idMatch) aid = idMatch[1];
                setActionBusy('#album-btn', '#album-progress', true, '解析中...');
                $.ajax({
                    url: '/Album',
                    method: 'GET',
                    data: { id: aid },
                    dataType: 'json',
                    timeout: 90000
                }).done(function(data) {
                    if (data.status === 200) {
                        const al = data.data.album;
                        $('#album-cover').attr('src', al.coverImgUrl);
                        $('#album-name').text(al.name);
                        $('#album-artist').text(al.artist);
                        $('#album-desc').text(al.description || '');
                        $('#album-count').text(al.songs.length);
                        $('#album-tracks').empty();
                        al.songs.forEach(function(song, idx) {
                            const item = `<li class="list-group-item d-flex justify-content-between align-items-center">
                                <div class="list-main">
                                    <img src="${song.picUrl}" alt="cover" class="track-cover">
                                    <strong class="playlist-title">${idx+1}. ${song.name}</strong> - <span>${song.artists}</span> <span class="text-muted">[${song.album}]</span>
                                </div>
                                <div class="list-actions">
                                    <button class="btn btn-sm btn-outline-primary select-song me-2" data-id="${song.id}" data-name="${song.name}">解析</button>
                                    <button class="btn btn-sm btn-success download-song" data-id="${song.id}" data-name="${song.name}">下载</button>
                                </div>
                            </li>`;
                            $('#album-tracks').append(item);
                        });
                        $('#album-result').removeClass('d-none');
                    } else {
                        $('#album-result').removeClass('d-none');
                        $('#album-tracks').html('<li class="list-group-item">专辑解析失败：' + ((data && data.data && data.data.msg) || '未知错误') + '</li>');
                    }
                }).fail(function(xhr, status) {
                    alert(status === 'timeout' ? '解析专辑超时，请稍后重试' : '解析专辑失败，请检查网络后重试');
                }).always(function() {
                    setActionBusy('#album-btn', '#album-progress', false);
                });
            });

            const DOWNLOAD_TARGET_KEY = 'netease_download_target';
            let downloadTarget = 'server';
            try {
                if (localStorage.getItem(DOWNLOAD_TARGET_KEY) === 'local') {
                    downloadTarget = 'local';
                }
            } catch (e) {}

            function syncDownloadTargetUI() {
                $('input[name="download_target"][value="' + downloadTarget + '"]').prop('checked', true);
            }

            function setDownloadTarget(target) {
                downloadTarget = target === 'local' ? 'local' : 'server';
                try {
                    localStorage.setItem(DOWNLOAD_TARGET_KEY, downloadTarget);
                } catch (e) {}
                syncDownloadTargetUI();
            }

            const DOWNLOAD_SIDECAR_KEY = 'netease_download_sidecar';
            let downloadSidecar = false;
            try {
                downloadSidecar = localStorage.getItem(DOWNLOAD_SIDECAR_KEY) === '1';
            } catch (e) {}

            function syncDownloadSidecarUI() {
                $('#download-sidecar').prop('checked', downloadSidecar);
            }

            function setDownloadSidecar(enabled) {
                downloadSidecar = !!enabled;
                try {
                    localStorage.setItem(DOWNLOAD_SIDECAR_KEY, downloadSidecar ? '1' : '0');
                } catch (e) {}
                syncDownloadSidecarUI();
            }

            function resetDownloadUI() {
                setActionBusy('#download-btn', '#download-progress', false);
            }

            syncDownloadTargetUI();
            syncDownloadSidecarUI();

            $(document).on('change', 'input[name="download_target"]', function() {
                setDownloadTarget($(this).val());
            });

            $(document).on('change', '#download-sidecar', function() {
                setDownloadSidecar($(this).is(':checked'));
            });

            // 本地下载：先请求服务端生成/获取音频，再用隐藏 iframe 触发浏览器下载
            function startLocalDownload(musicId, quality) {
                $('#download-local-hint').addClass('d-none');
                $.ajax({
                    url: '/Download',
                    method: 'POST',
                    data: { id: musicId, quality: quality, format: 'json', local: '1', sidecar: '0' },
                    dataType: 'json',
                    success: function(data) {
                        if (!(data && data.status === 200 && data.data && data.data.filename)) {
                            alert('下载失败：' + ((data && data.message) || '未知错误'));
                            return;
                        }
                        const info = data.data;
                        $('.file-download-frame').remove();
                        triggerBrowserFileDownload(info.filename, info.download_token || null);
                        $('#download-local-hint')
                            .text('已提交下载请求，浏览器将开始下载')
                            .removeClass('d-none');
                    },
                    error: function(xhr) {
                        let msg = '下载出错，请重试';
                        try {
                            const res = JSON.parse(xhr.responseText);
                            if (res && res.message) msg = '下载失败：' + res.message;
                        } catch (e) {}
                        alert(msg);
                    },
                    complete: function() {
                        resetDownloadUI();
                    }
                });
            }

            function triggerBrowserFileDownload(filename, token) {
                const frame = document.createElement('iframe');
                frame.className = 'file-download-frame download-hidden';
                if (token) {
                    frame.src = '/download/file?token=' + encodeURIComponent(token);
                } else {
                    frame.src = '/download/file?name=' + encodeURIComponent(filename);
                }
                document.body.appendChild(frame);
            }

            // 本地模式 + 外挂文件：先请求服务端生成音频与同名歌词/封面，再分别触发浏览器下载
            function startLocalSidecarDownload(musicId, quality) {
                $('#download-local-hint').addClass('d-none');
                $.ajax({
                    url: '/Download',
                    method: 'POST',
                    data: { id: musicId, quality: quality, format: 'json', sidecar: '1', local: '1' },
                    dataType: 'json',
                    success: function(data) {
                        if (!(data && data.status === 200 && data.data && data.data.filename)) {
                            alert('下载失败：' + ((data && data.message) || '未知错误'));
                            return;
                        }
                        const info = data.data;
                        const sidecars = info.sidecars || {};
                        const jobs = [{ filename: info.filename, token: info.download_token || null }];
                        const warnings = [];
                        ['lyrics', 'cover'].forEach(function(key) {
                            const item = sidecars[key];
                            if (item && item.filename) {
                                jobs.push({ filename: item.filename, token: item.token || null });
                            } else if (item && item.error) {
                                warnings.push((key === 'lyrics' ? '歌词' : '封面') + '：' + item.error);
                            }
                        });
                        $('.file-download-frame').remove();
                        jobs.forEach(function(job) {
                            triggerBrowserFileDownload(job.filename, job.token);
                        });
                        $('#download-local-hint')
                            .text('已提交 ' + jobs.length + ' 个文件下载请求，浏览器将依次下载（可能提示允许多个文件下载）')
                            .removeClass('d-none');
                        if (warnings.length) {
                            alert('部分外挂文件未生成：\n' + warnings.join('\n'));
                        }
                        console.log('本地下载任务: ' + jobs.map(function(job) { return job.filename; }).join(', '));
                    },
                    error: function(xhr) {
                        let msg = '下载出错，请重试';
                        try {
                            const res = JSON.parse(xhr.responseText);
                            if (res && res.message) msg = '下载失败：' + res.message;
                        } catch (e) {}
                        alert(msg);
                    },
                    complete: function() {
                        resetDownloadUI();
                    }
                });
            }

            // 音乐下载功能
            $('#download-btn').on('click', function() {
                if ($(this).prop('disabled')) return;
                const musicId = $('#download_id').val().trim();
                const quality = $('#download_quality').val();
                
                if (!musicId) {
                    alert('请输入音乐ID或URL');
                    return;
                }
                
                // 提取ID（支持URL格式）
                let processedId = musicId;
                const idMatch = musicId.match(/song\?id=(\d+)/);
                if (idMatch) {
                    processedId = idMatch[1];
                }
                
                $('#download-local-hint').addClass('d-none');

                // 显示进度条并禁用按钮，防止重复提交
                setActionBusy('#download-btn', '#download-progress', true, '下载中...');

                if (downloadTarget === 'local') {
                    if (downloadSidecar) {
                        startLocalSidecarDownload(processedId, quality);
                    } else {
                        startLocalDownload(processedId, quality);
                    }
                    return;
                }
                
                // 服务器模式：只保存到 data/downloads 目录，不在浏览器二次下载
                $.ajax({
                    url: '/Download',
                    method: 'POST',
                    data: { id: processedId, quality: quality, format: 'json', sidecar: downloadSidecar ? '1' : '0' },
                    dataType: 'json',
                    success: function(data) {
                        if (data && data.status === 200 && data.data) {
                            const filename = data.data.filename || '';
                            let msg = '✅ 音乐已保存到服务器 data/downloads 目录：\n' + filename;
                            const sidecars = data.data.sidecars || {};
                            const warnings = [];
                            if (sidecars.lyrics) {
                                if (sidecars.lyrics.filename) msg += '\n歌词：' + sidecars.lyrics.filename;
                                else if (sidecars.lyrics.error) warnings.push('歌词：' + sidecars.lyrics.error);
                            }
                            if (sidecars.cover) {
                                if (sidecars.cover.filename) msg += '\n封面：' + sidecars.cover.filename;
                                else if (sidecars.cover.error) warnings.push('封面：' + sidecars.cover.error);
                            }
                            if (warnings.length) {
                                msg += '\n\n部分外挂文件未生成：\n' + warnings.join('\n');
                            }
                            alert(msg);
                            console.log(`保存完成: ${filename}`);
                        } else {
                            alert('下载失败：' + ((data && data.message) || '未知错误'));
                        }
                    },
                    error: function(xhr) {
                        let msg = '下载出错，请重试';
                        try {
                            const res = JSON.parse(xhr.responseText);
                            if (res && res.message) msg = '下载失败：' + res.message;
                        } catch (e) {}
                        alert(msg);
                    },
                    complete: function() {
                        resetDownloadUI();
                    }
                });
            });

            // 列表中的下载按钮点击事件
            // 下载按钮点击跳转到下载功能
            $(document).on('click', '.download-song', function() {
                const musicId = $(this).data('id');
                const songName = $(this).data('name');
                
                if (!musicId) {
                    alert('无法获取音乐ID');
                    return;
                }
                
                // 填充下载ID并跳转到下载功能区域
                $('#download_id').val(musicId);
                $('#mode-select').val('download').trigger('change');
                $('html,body').animate({scrollTop: $('#main-form').offset().top}, 300);
            });

            // 扫码登录获取 Cookie
            let qrPollTimer = null;
            let qrDeadline = 0;
            let qrRequestSeq = 0;

            function stopQrPolling() {
                if (qrPollTimer) {
                    clearInterval(qrPollTimer);
                    qrPollTimer = null;
                }
            }

            function setQrStatus(text, cls) {
                $('#qr-login-status')
                    .removeClass('text-muted text-success text-danger text-primary')
                    .addClass(cls || 'text-muted')
                    .text(text);
            }

            function loadQrCode() {
                stopQrPolling();
                const seq = ++qrRequestSeq;
                $('#qr-login-img').addClass('d-none').attr('src', '');
                $('#qr-login-refresh').addClass('d-none');
                $('#qr-login-loading').removeClass('d-none');
                setQrStatus('', 'text-muted');

                $.post('/qr/generate', {}, function(data) {
                    if (seq !== qrRequestSeq) return;
                    if (!data || data.status !== 200 || !data.data) {
                        $('#qr-login-loading').addClass('d-none');
                        $('#qr-login-refresh').removeClass('d-none');
                        setQrStatus((data && data.message) || '生成二维码失败', 'text-danger');
                        return;
                    }
                    const key = data.data.key;
                    $('#qr-login-loading').addClass('d-none');
                    $('#qr-login-img').attr('src', data.data.qr_data_uri).removeClass('d-none');
                    setQrStatus('请使用网易云音乐 App 扫码登录', 'text-muted');
                    qrDeadline = Date.now() + 180 * 1000;

                    qrPollTimer = setInterval(function() {
                        if (Date.now() > qrDeadline) {
                            stopQrPolling();
                            $('#qr-login-img').addClass('d-none');
                            setQrStatus('二维码已过期，请点击刷新', 'text-danger');
                            $('#qr-login-refresh').removeClass('d-none');
                            return;
                        }
                        $.get('/qr/status', { key: key }, function(res) {
                            if (seq !== qrRequestSeq) return;
                            if (res && res.status === 200 && res.data) {
                                const state = res.data.state;
                                if (state === 'waiting') {
                                    setQrStatus('等待扫码...', 'text-muted');
                                } else if (state === 'scanned') {
                                    setQrStatus('已扫码，请在手机上确认登录', 'text-primary');
                                } else if (state === 'expired') {
                                    stopQrPolling();
                                    $('#qr-login-img').addClass('d-none');
                                    setQrStatus('二维码已过期，请点击刷新', 'text-danger');
                                    $('#qr-login-refresh').removeClass('d-none');
                                } else if (state === 'success') {
                                    stopQrPolling();
                                    setQrStatus('登录成功，Cookie 已保存', 'text-success');
                                }
                            } else {
                                stopQrPolling();
                                setQrStatus((res && res.message) || '检查登录状态失败', 'text-danger');
                                $('#qr-login-refresh').removeClass('d-none');
                            }
                        }, 'json').fail(function() {
                            if (seq !== qrRequestSeq) return;
                            stopQrPolling();
                            setQrStatus('检查登录状态失败，请点击刷新重试', 'text-danger');
                            $('#qr-login-refresh').removeClass('d-none');
                        });
                    }, 2500);
                }, 'json').fail(function() {
                    if (seq !== qrRequestSeq) return;
                    $('#qr-login-loading').addClass('d-none');
                    $('#qr-login-refresh').removeClass('d-none');
                    setQrStatus('请求二维码失败，请稍后重试', 'text-danger');
                });
            }

            let settingsModalInstance = null;
            let qrLoginModalInstance = null;
            let pendingQrLogin = false;

            function getSettingsModal() {
                if (!settingsModalInstance) {
                    settingsModalInstance = new bootstrap.Modal(document.getElementById('settingsModal'));
                }
                return settingsModalInstance;
            }

            function getQrLoginModal() {
                if (!qrLoginModalInstance) {
                    qrLoginModalInstance = new bootstrap.Modal(document.getElementById('qrLoginModal'));
                }
                return qrLoginModalInstance;
            }

            $('#settings-btn').on('click', function() {
                syncDownloadTargetUI();
                syncDownloadSidecarUI();
                getSettingsModal().show();
            });

            $('#settings-qr-login-btn').on('click', function() {
                pendingQrLogin = true;
                getSettingsModal().hide();
            });

            $('#settingsModal').on('hidden.bs.modal', function() {
                if (!pendingQrLogin) return;
                pendingQrLogin = false;
                getQrLoginModal().show();
                loadQrCode();
            });

            $('#qr-login-refresh').on('click', loadQrCode);
            $('#qrLoginModal').on('hidden.bs.modal', function() {
                stopQrPolling();
                qrRequestSeq++;
            });
        });
