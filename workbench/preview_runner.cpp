#include <QKeyEvent>
#include <QMouseEvent>
#include <QCoreApplication>
#include <QDir>
#include <QElapsedTimer>
#include <QFile>
#include <QFileInfo>
#include <QImage>
#include <QSaveFile>
#include <QJsonArray>
#include <QJsonDocument>
#include <QProcess>
#include <QQmlExtensionPlugin>
#include <QStandardPaths>
#include <QTemporaryDir>
#include <QTimer>
#include <QUuid>
#include <QHash>
#include <QUrl>
#include <QVariantMap>
#include <QtQml/qqml.h>
#include <windows.h>
#include <wtsapi32.h>
#pragma comment(lib,"wtsapi32.lib")
#include <memory>
#include "homereel.h"

using namespace Qt::StringLiterals;

class PreviewRunner : public QObject
{
    Q_OBJECT
public:
    Q_SIGNAL void navigateHistory(int direction);
    Q_INVOKABLE void watchNavigation(){ QCoreApplication::instance()->installEventFilter(this); }
    bool eventFilter(QObject *,QEvent *event) override {
        if(event->type()==QEvent::ShortcutOverride||event->type()==QEvent::KeyPress){
            auto k=static_cast<QKeyEvent*>(event);
            bool alt=k->modifiers()==Qt::AltModifier;
            bool back=(alt&&k->key()==Qt::Key_Left)||k->key()==Qt::Key_Back;
            if(back||(alt&&k->key()==Qt::Key_Right)||k->key()==Qt::Key_Forward){
                event->accept();
                if(event->type()==QEvent::KeyPress&&!k->isAutoRepeat())emit navigateHistory(back?-1:1);
                return true;
            }
        }
        if(event->type()==QEvent::MouseButtonPress||event->type()==QEvent::MouseButtonRelease){
            auto b=static_cast<QMouseEvent*>(event)->button();
            if(b==Qt::BackButton||b==Qt::ForwardButton){
                if(event->type()==QEvent::MouseButtonRelease)emit navigateHistory(b==Qt::BackButton?-1:1);
                event->accept();return true;
            }
        }
        return false;
    }
    Q_INVOKABLE QString setFrameWallpaper(const QString &capture)
    {
        QImage frame(capture);
        QFile::remove(capture);
        if (frame.isNull())
            return u"Could not read the captured video frame."_s;
        QDir directory(QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation));
        if (!directory.mkpath(u"Wallpaper"_s))
            return u"Could not create the wallpaper folder."_s;
        const QString path = QDir::toNativeSeparators(directory.filePath(u"Wallpaper/current.bmp"_s));
        QSaveFile image(path);
        if (!image.open(QIODevice::WriteOnly) || !frame.save(&image, "BMP") || !image.commit())
            return u"Could not save the wallpaper image."_s;
        auto windowsPath = path.toStdWString();
        if (!SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, windowsPath.data(),
                                   SPIF_UPDATEINIFILE | SPIF_SENDCHANGE))
            return u"Windows could not apply the wallpaper."_s;
        return {};
    }
    QTemporaryDir playlists;
    int playlistNumber=0;
    Q_INVOKABLE QVariantMap homeChunk(QString key, int offset) {
        if(key.size()!=32 || offset<0)return {{"done",true}};
        for(QChar c:key)if(!QStringLiteral("0123456789abcdef").contains(c))return {{"done",true}};
        QDir dir(QDir::tempPath()+"/pmc-home-"+key);
        bool done=!dir.exists() || dir.exists("done");
        QFile file(dir.filePath("v.webm"));
        QByteArray data;
        if(file.open(QIODevice::ReadOnly) && file.seek(offset))data=file.read(384*1024);
        return {{"done",done&&data.isEmpty()},{"data",QString::fromLatin1(data.toBase64())}};
    }
    QHash<QString,QProcess*> reads;
    Q_INVOKABLE QString readAsync(QString json){
        auto op=QJsonDocument::fromJson(json.toUtf8()).object()["op"].toString();
        if((op!="get"&&op!="readMatte")||json.size()>4096||reads.size()>=5)return {};
        auto id=QUuid::createUuid().toString();
        auto p=new QProcess(this);reads[id]=p;
        p->setWorkingDirectory(QCoreApplication::applicationDirPath());
        p->setCreateProcessArgumentsModifier([](auto *args){args->flags |= CREATE_NO_WINDOW;});
        p->start(runtime()+"python.exe",{tools()+"enhancement/library_store.py"});
        p->write(json.toUtf8());p->closeWriteChannel();
        QTimer::singleShot(30000,p,[this,id,p]{reads.remove(id);p->kill();p->deleteLater();});
        return id;
    }
    Q_INVOKABLE QVariantMap readResult(QString id){
        auto p=reads.value(id);if(!p)return {};
        if(p->state()!=QProcess::NotRunning)return {{"waiting",true}};
        reads.remove(id);p->deleteLater();
        return {{"payload",QString::fromUtf8(p->readAllStandardOutput())}};
    }
    Q_INVOKABLE QString libraryStore(QString json) {
        if(json.size()>32000000)return {};
        QProcess worker;
        worker.setWorkingDirectory(QCoreApplication::applicationDirPath());
        worker.setCreateProcessArgumentsModifier([](auto *args){args->flags |= CREATE_NO_WINDOW;});
        worker.start(runtime()+"python.exe",{tools()+"enhancement/library_store.py"});
        worker.write(json.toUtf8());worker.closeWriteChannel();
        if(!worker.waitForFinished(9500)||worker.exitCode()!=0)return {};
        return QString::fromUtf8(worker.readAllStandardOutput());
    }
    Q_INVOKABLE QString playlist(QString json) {
        if(!playlists.isValid() || json.size()>8000000)return {};
        QProcess worker;
        worker.setWorkingDirectory(QCoreApplication::applicationDirPath());
        worker.setCreateProcessArgumentsModifier([](auto *args){args->flags |= CREATE_NO_WINDOW;});
        worker.start(runtime()+"python.exe",{tools()+"enhancement/playlist.py"});
        worker.write(json.toUtf8());worker.closeWriteChannel();
        if(!worker.waitForFinished(6000)||worker.exitCode()!=0)return {};
        auto data=worker.readAllStandardOutput();
        QFile file(playlists.filePath(QString::number(++playlistNumber)+".edl"));
        if(!data.startsWith("# mpv")||!file.open(QIODevice::WriteOnly)||file.write(data)!=data.size())return {};
        return QUrl::fromLocalFile(file.fileName()).toString();
    }
    QProcess exporter;
    QString exportMessage;
    QString exportSource;
    Q_INVOKABLE QUrl playbackFile(bool copy) {
        auto status=exportCopy("status");
        if(copy && !status.startsWith("Saved "))return {};
        return QUrl::fromLocalFile(copy?status.mid(6):exportSource.isEmpty()?source:exportSource);
    }
    Q_INVOKABLE bool desktopLocked() {
        LPWSTR data=nullptr;
        DWORD size=0;
        if(WTSQuerySessionInformationW(WTS_CURRENT_SERVER_HANDLE,WTS_CURRENT_SESSION,WTSSessionInfoEx,&data,&size)){
            const auto info=reinterpret_cast<WTSINFOEXW*>(data);
            bool locked=size>=sizeof(WTSINFOEXW) && info->Level==1 &&
                info->Data.WTSInfoExLevel1.SessionFlags==WTS_SESSIONSTATE_LOCK;
            WTSFreeMemory(data);
            return locked;
        }
        HDESK d=OpenInputDesktop(0,FALSE,DESKTOP_READOBJECTS);
        if(!d)return true;
        CloseDesktop(d);return false;
    }
    Q_INVOKABLE QString exportCopy(QString effect) {
        if(effect=="estimate") return source.isEmpty()?QString():QString::number(QFileInfo(source).size()*4.0/1073741824.,'f',2);
        if(effect=="status"){
            if(exportSource.isEmpty())return {};
            auto lines=exporter.readAllStandardOutput().trimmed();
            if(!lines.isEmpty()) exportMessage=QString::fromUtf8(lines.split('\n').last());
            if(exporter.state()==QProcess::NotRunning && exporter.exitCode()!=0)return "Export failed or cancelled";
            return exportMessage;
        }
        if(effect=="stop"){exporter.write("stop\n");return "Stopping";}
        if(source.isEmpty() || exporter.state()!=QProcess::NotRunning)return "Choose a video or wait for the existing job.";
        if(!QStringList{"light","balanced","fsrcnn","anime4k","vsmlrt"}.contains(effect))return "Unsupported engine";
        exportSource=source;
        exporter.setCreateProcessArgumentsModifier([](auto *args){args->flags |= CREATE_NO_WINDOW;});
        exporter.setWorkingDirectory(QCoreApplication::applicationDirPath());
        exporter.start(runtime()+"python.exe",{"-u",tools()+"enhancement/export.py",source,effect});
        return exportMessage="Preparing copy";
    }
    explicit PreviewRunner(QObject *parent = nullptr) : QObject(parent)
    {
        QDir::setCurrent(QCoreApplication::applicationDirPath());
        for (const auto &lib : {"python314.dll","python3.dll","vapoursynth.dll","VSScript.dll"}) {
            auto path = QDir::toNativeSeparators(runtime()+QString::fromLatin1(lib)).toStdWString();
            LoadLibraryExW(path.c_str(), nullptr, LOAD_WITH_ALTERED_SEARCH_PATH);
        }
        qputenv("PATH", qgetenv("PATH") + ";" + QDir::toNativeSeparators(runtime()).toLocal8Bit());
        process.setCreateProcessArgumentsModifier([](auto *args) { args->flags |= CREATE_NO_WINDOW; });
        timer.setSingleShot(true);
        connect(&process, &QProcess::finished, this, &PreviewRunner::finished);
        connect(&process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError problem) {
            if (problem == QProcess::FailedToStart)
                fail(u"Could not start the preview engine."_s);
        });
        connect(&timer, &QTimer::timeout, this, [this] {
            fail(u"The preview engine timed out."_s);
            process.kill();
        });
    }

    ~PreviewRunner() override
    {
        stage = Stage::Idle;
        if (process.state() != QProcess::NotRunning) {
            process.kill();
            process.waitForFinished(3000);
        }
    }

    Q_INVOKABLE void setSource(const QUrl &url)
    {
        if (busy() || !url.isLocalFile())
            return;
        const QFileInfo file(url.toLocalFile());
        if (!file.isFile() || !file.isReadable())
            return;
        source = file.absoluteFilePath();
        job.reset();
        stage = Stage::Idle;
        error.clear();
    }

    Q_INVOKABLE QUrl startFolder() const
    {
        const auto videos = QStandardPaths::writableLocation(QStandardPaths::MoviesLocation);
        return QUrl::fromLocalFile(QDir(videos).exists() ? videos : QDir::homePath());
    }

    Q_INVOKABLE void cancel()
    {
        if (busy()) {
            stage = Stage::Idle;
            timer.stop();
            process.kill();
        }
    }

    Q_INVOKABLE void clear()
    {
        for(auto p:reads){p->kill();p->deleteLater();}
        reads.clear();
        exportSource.clear();
        exportMessage.clear();
        cancel();
        source.clear();
        error.clear();
        stage = Stage::Idle;
        if (process.state() == QProcess::NotRunning)
            job.reset();
    }

    Q_INVOKABLE QVariantMap status() const
    {
        return {{u"ok"_s, true}, {u"source"_s, QFileInfo(source).fileName()}, {u"busy"_s, busy()},
                {u"ready"_s, stage == Stage::Ready}, {u"error"_s, error},
                {u"seconds"_s, elapsedSeconds}, {u"mlrt"_s, mlrtAvailable()}};
    }

    Q_INVOKABLE QVariantMap render(const QString &effect, double timestamp)
    {
        if (busy() || process.state() != QProcess::NotRunning)
            return rejected(u"A preview is already running."_s);
        if (source.isEmpty())
            return rejected(u"Choose a video first."_s);
        if (effect != u"light" && effect != u"balanced" && effect != u"fsrcnn"
            && effect != u"anime4k" && effect != u"vsmlrt")
            return rejected(u"This enhancement is unavailable."_s);
        if (effect == u"vsmlrt" && !mlrtAvailable())
            return rejected(u"The VapourSynth runtime or model is missing."_s);
        job = std::make_unique<QTemporaryDir>(u"scenehub-preview-XXXXXX"_s);
        if (!job->isValid())
            return rejected(u"Could not create a temporary preview folder."_s);
        preset = effect;
        start = QString::number(qBound(0.0, timestamp, 86400.0), 'f', 2);
        error.clear();
        elapsedSeconds = 0;
        elapsed.restart();
        stage = Stage::Original;
        runFfmpeg(source, baseFilter(), resultPath(false), true, false);
        return status();
    }

    Q_INVOKABLE QVariantMap readChunk(const QString &version, int offset) const
    {
        if (stage != Stage::Ready || offset < 0 || (version != u"original" && version != u"enhanced"))
            return rejected(u"The preview is unavailable."_s);
        QFile file(resultPath(version == u"enhanced"));
        if (!file.open(QIODevice::ReadOnly) || file.size() > 8 * 1024 * 1024 || !file.seek(offset))
            return rejected(u"Could not read the preview."_s);
        const QByteArray chunk = file.read(256 * 1024);
        return {{u"ok"_s, true}, {u"data"_s, QString::fromLatin1(chunk.toBase64())},
                {u"next"_s, file.pos()}, {u"done"_s, file.atEnd()}};
    }

private:
    enum class Stage { Idle, Original, VsSource, VsRender, Enhanced, Ready };
    Stage stage = Stage::Idle;
    QProcess process;
    QTimer timer;
    QElapsedTimer elapsed;
    std::unique_ptr<QTemporaryDir> job;
    QString source, preset, start, error;
    double elapsedSeconds = 0;

    bool busy() const { return stage != Stage::Idle && stage != Stage::Ready; }
    static QString tools() { return QCoreApplication::applicationDirPath() + u"/tools/"_s; }
    static QString runtime() { return tools() + u"enhancement/vapoursynth/"_s; }
    static bool mlrtAvailable()
    {
        for (const auto &name : {u"python.exe"_s, u"vspipe.exe"_s, u"ffms2.dll"_s,
                                u"vsncnn.dll"_s, u"model.onnx"_s})
            if (!QFileInfo::exists(runtime() + name))
                return false;
        return true;
    }
    static QVariantMap rejected(const QString &message) { return {{u"ok"_s, false}, {u"error"_s, message}}; }
    QString resultPath(bool enhanced) const { return job->filePath(enhanced ? u"enhanced.webm"_s : u"original.webm"_s); }
    void fail(const QString &message)
    {
        stage = Stage::Idle;
        error = message;
        timer.stop();
    }
    QString baseFilter() const
    {
        if (preset == u"vsmlrt")
            return u"scale=w='min(iw,320)':h='min(ih,240)':force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,fps=12"_s;
        return u"scale=w='min(iw,640)':h='min(ih,480)':force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,fps=24"_s;
    }

    void runFfmpeg(const QString &input, const QString &filter, const QString &output, bool seek, bool gpu)
    {
        QStringList args{u"-nostdin"_s,u"-hide_banner"_s,u"-loglevel"_s,u"error"_s,u"-y"_s,u"-filter_threads"_s,u"3"_s};
        if (gpu)
            args << u"-init_hw_device"_s << u"vulkan=vk"_s << u"-filter_hw_device"_s << u"vk"_s;
        if (seek)
            args << u"-ss"_s << start;
        args << u"-protocol_whitelist"_s << u"file,pipe,crypto"_s << u"-i"_s << input
             << u"-map"_s << u"0:v:0"_s << u"-an"_s << u"-sn"_s << u"-t"_s << u"5"_s;
        if (!filter.isEmpty())
            args << u"-vf"_s << filter;
        if (output.endsWith(u".mkv"_s))
            args << u"-c:v"_s << u"ffv1"_s;
        else
            args << u"-c:v"_s << u"libvpx-vp9"_s << u"-threads"_s << u"4"_s << u"-deadline"_s
                 << u"realtime"_s << u"-cpu-used"_s << u"6"_s << u"-b:v"_s << u"3M"_s
                 << u"-pix_fmt"_s << u"yuv420p"_s;
        args << output;
        process.setWorkingDirectory(tools() + u"enhancement"_s);
        process.start(tools() + u"ffmpeg.exe"_s, args);
        timer.start(90000);
    }

    static QString quote(const QString &path)
    {
        const auto json = QString::fromUtf8(QJsonDocument(QJsonArray{QDir::fromNativeSeparators(path)}).toJson(QJsonDocument::Compact));
        return json.mid(1, json.size() - 2);
    }

    void startVapourSynth()
    {
        QFile script(job->filePath(u"preview.vpy"_s));
        if (!script.open(QIODevice::WriteOnly)) {
            fail(u"Could not prepare VapourSynth."_s);
            return;
        }
        const QString commands =
            u"import vapoursynth as vs\ncore = vs.core\ncore.num_threads = 2\n"_s
            + u"core.std.LoadPlugin("_s + quote(runtime() + u"ffms2.dll"_s) + u")\n"_s
            + u"core.std.LoadPlugin("_s + quote(runtime() + u"vsncnn.dll"_s) + u")\n"_s
            + u"device = 0\nfor i in range(8):\n    try:\n        if core.ncnn.DeviceProperties(i)['type'] == 0:\n            device = i\n            break\n    except vs.Error:\n        break\n"_s
            + u"clip = core.ffms2.Source("_s + quote(job->filePath(u"source.mkv"_s)) + u")\n"_s
            + u"clip = core.resize.Bicubic(clip, format=vs.RGBS, matrix_in_s='709')\n"_s
            + u"clip = core.ncnn.Model([clip], network_path="_s + quote(runtime() + u"model.onnx"_s)
            + u", builtin=False, tilesize=[160, 120], overlap=[8, 8], device_id=device, num_streams=1)\n"_s
            + u"core.resize.Bicubic(clip, format=vs.YUV420P8, matrix_s='709').set_output()\n"_s;
        script.write(commands.toUtf8());
        script.close();
        stage = Stage::VsRender;
        process.setWorkingDirectory(runtime());
        process.start(runtime() + u"vspipe.exe"_s, {u"--container"_s,u"y4m"_s,script.fileName(),job->filePath(u"enhanced.y4m"_s)});
        timer.start(210000);
    }

    void finished(int exitCode, QProcess::ExitStatus exitStatus)
    {
        timer.stop();
        const auto diagnostic = QString::fromLocal8Bit(process.readAllStandardError()).trimmed();
        process.readAllStandardOutput();
        if (stage == Stage::Idle) {
            job.reset();
            return;
        }
        if (exitCode != 0 || exitStatus != QProcess::NormalExit) {
            fail(diagnostic.isEmpty() ? u"The preview engine stopped."_s : diagnostic.last(460));
            return;
        }
        if (stage == Stage::Original) {
            if (preset == u"vsmlrt") {
                stage = Stage::VsSource;
                runFfmpeg(source, baseFilter(), job->filePath(u"source.mkv"_s), true, false);
                return;
            }
            stage = Stage::Enhanced;
            const bool gpu = preset == u"fsrcnn" || preset == u"anime4k";
            QString filter = baseFilter();
            if (gpu) {
                filter += u",libplacebo=w=iw*2:h=ih*2:format=yuv420p:custom_shader_path="_s
                    + (preset == u"fsrcnn" ? u"fsrcnnx.glsl"_s : u"anime4k.glsl"_s);
            } else {
                filter += preset == u"light" ? u",hqdn3d=0.8:0.8:1.6:1.6,unsharp=5:5:0.2:3:3:0"_s
                                             : u",hqdn3d=1.5:1.5:3:3,unsharp=5:5:0.4:3:3:0"_s;
            }
            runFfmpeg(source, filter, resultPath(true), true, gpu);
        } else if (stage == Stage::VsSource) {
            startVapourSynth();
        } else if (stage == Stage::VsRender) {
            stage = Stage::Enhanced;
            runFfmpeg(job->filePath(u"enhanced.y4m"_s), {}, resultPath(true), false, false);
        } else {
            if (QFileInfo(resultPath(false)).size() <= 1024 || QFileInfo(resultPath(true)).size() <= 1024) {
                fail(u"No frames were found at that start time."_s);
                return;
            }
            elapsedSeconds = elapsed.elapsed() / 1000.0;
            stage = Stage::Ready;
        }
    }
};

class SceneHubEnhancementPlugin final : public QQmlExtensionPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QQmlExtensionInterface_iid)
public:
    void registerTypes(const char *uri) override { qmlRegisterType<LiveReel>(uri,1,0,"LiveReel");qmlRegisterType<FramePlane>(uri,1,0,"FramePlane");qmlRegisterType<PreviewRunner>(uri, 1, 0, "PreviewRunner"); }
};

#include "preview_runner.moc"
