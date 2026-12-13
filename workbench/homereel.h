#include <QTimer>
#include <QElapsedTimer>
#include <QVector4D>
#include <QVector2D>
#include <QJsonArray>
#include <QJsonDocument>
#include <windows.h>
#undef max
#undef min
#include <QQuickPaintedItem>
#include <QQuickWindow>
#include <QPainter>
#include <QJsonObject>
#include <atomic>
#include <thread>
#include <deque>
#include <mutex>
#include <condition_variable>
#include <algorithm>
#include <cmath>
#include "mpv/render.h"

namespace api {
inline HMODULE dll=LoadLibraryW(L"libmpv-2.dll");
#define FN(n) inline auto n=reinterpret_cast<decltype(&mpv_##n)>(GetProcAddress(dll,"mpv_" #n))
FN(create);FN(set_option_string);FN(initialize);FN(terminate_destroy);FN(command_async);
FN(wait_event);FN(render_context_create);FN(render_context_free);FN(render_context_render);
FN(render_context_update);FN(render_context_set_update_callback);FN(get_property);
#undef FN
}

class FramePlane:public QQuickPaintedItem {
 Q_OBJECT
public:
 QImage pixels;
 void paint(QPainter *p) override {
   p->drawImage(boundingRect(),pixels);
 }
 void publish(QImage image){
   pixels=image;
   if(textureSize()!=image.size())setTextureSize(image.size());
   update();
 }
};

struct Deck {
 mpv_handle* h=nullptr;
 mpv_render_context* ctx=nullptr;
 std::atomic<bool> dirty=false,quit=false;
 std::thread renderer;
 std::mutex mutex;
 std::condition_variable wake;
 std::deque<QImage> pending;
 QSize renderSize;
 int generation=0;std::atomic<int> missed=0;
 bool publishable=false;
 void request(){dirty=true;wake.notify_one();}
 FramePlane* plane=nullptr;
 double fps=0;
 int shot=-1,level=-1,frames=0;
 bool started=false,ready=false,running=false;
 QSize size;
 QElapsedTimer loading;
 void command(std::initializer_list<const char*> args){
    std::vector<const char*> cmd(args);cmd.push_back(nullptr);
    api::command_async(h,0,cmd.data());
 }
 void prop(const char* k,double v){command({"set",k,QByteArray::number(v,'f',6).constData()});}
 bool init(bool home,bool compact){
    if(!api::create||!(h=api::create()))return false;
    for(auto k:{"config","terminal","osc","input-default-bindings","audio-display","cache-on-disk","load-scripts","sub-auto","ytdl"})
        api::set_option_string(h,k,"no");
    api::set_option_string(h,"vo","libmpv");
    // The compositor owns the excerpt clock. Do not let independent audio
    // clocks discard source pictures during short crossfades.
    api::set_option_string(h,"framedrop","no");
    api::set_option_string(h,"video-timing-offset","0.025");
    api::set_option_string(h,"hwdec","no");
    api::set_option_string(h,"pause","yes");
    api::set_option_string(h,"keep-open","yes");
    api::set_option_string(h,"hr-seek","yes");
    api::set_option_string(h,"sid","no");
    api::set_option_string(h,"osd-level","0");
    api::set_option_string(h,"volume","0");
    api::set_option_string(h,"vd-lavc-threads","4");
    api::set_option_string(h,"demuxer-max-bytes",compact?"8MiB":"32MiB");
    api::set_option_string(h,"demuxer-max-back-bytes","1MiB");
    if(home)api::set_option_string(h,"aid","no");
    if(api::initialize(h)<0)return false;
    mpv_render_param params[]={{MPV_RENDER_PARAM_API_TYPE,(void*)"sw"},{MPV_RENDER_PARAM_INVALID,nullptr}};
    if(api::render_context_create(&ctx,h,params)<0)return false;
    api::render_context_set_update_callback(ctx,[](void*d){static_cast<Deck*>(d)->request();},this);
    quit=false;missed=0;
    renderer=std::thread([this]{
       while(!quit){
         std::unique_lock<std::mutex> lock(mutex);
         wake.wait_for(lock,std::chrono::milliseconds(10),[this]{return quit||dirty;});
         if(quit)break;
         if(!dirty.exchange(false))continue;
         auto sz=renderSize;int epoch=generation;bool show=publishable;
         lock.unlock();render(sz,epoch,show);
       }
    });
    return true;
 }
 void clear(){
    quit=true;wake.notify_one();if(renderer.joinable())renderer.join();
    pending.clear();renderSize={};publishable=false;
    if(ctx){api::render_context_set_update_callback(ctx,nullptr,nullptr);api::render_context_free(ctx);ctx=nullptr;}
    if(h){api::terminate_destroy(h);h=nullptr;}
    shot=-1;ready=running=started=false;frames=0;size=QSize();
 }
 ~Deck(){clear();}
 void run(bool play,int volume){
    if(!h)return;
    if(level!=volume){level=volume;prop("volume",volume);}
    if(running!=play){running=play;command({"set","pause",play?"no":"yes"});}
 }
 void load(int index,QString path,double start,double speed){
    {std::lock_guard<std::mutex> lock(mutex);++generation;publishable=false;pending.clear();}
    run(false,0);
    while(api::wait_event(h,0)->event_id!=MPV_EVENT_NONE){}
    ready=started=false;shot=index;level=-1;loading.start();
    command({"loadfile",path.toUtf8().constData(),"replace","-1",
      ("start="+QByteArray::number(start,'f',8)+",pause=yes").constData()});
    prop("speed",speed);
 }
 int dim(const char* name){
    int64_t v=0;api::get_property(h,name,MPV_FORMAT_INT64,&v);
    return int(v);
 }
 void pump(){
    if(!ctx)return;
    for(;;){
      auto e=api::wait_event(h,0);
      if(e->event_id==MPV_EVENT_NONE)break;
      if(e->event_id==MPV_EVENT_START_FILE){started=false;ready=false;}
      if(e->event_id==MPV_EVENT_PLAYBACK_RESTART){started=true;}
      if(e->event_id==MPV_EVENT_VIDEO_RECONFIG || e->event_id==MPV_EVENT_PLAYBACK_RESTART){
        size=QSize(dim("dwidth"),dim("dheight"));
        api::get_property(h,"container-fps",MPV_FORMAT_DOUBLE,&fps);
        std::lock_guard<std::mutex> lock(mutex);
        renderSize=size;publishable=started;request();
      }
    }
    QImage img;
    {std::lock_guard<std::mutex> lock(mutex);if(!pending.empty()){img.swap(pending.front());pending.pop_front();}}
    if(!img.isNull()&&started){plane->publish(img);frames++;ready=true;}
 }
 void render(QSize size,int epoch,bool show){
    api::render_context_update(ctx);
    // Acknowledge the first paused render even before VIDEO_RECONFIG.
    // Otherwise libmpv waits for the VO timeout and discards the first frame.
    if(size.isEmpty()){size=QSize(16,16);show=false;}
    if(size.width()>8192||size.height()>8192)return;
    QImage img(size,QImage::Format_RGB32);
    int wh[]={size.width(),size.height()},block=0;
    size_t stride=img.bytesPerLine();
    mpv_render_param params[]={{MPV_RENDER_PARAM_SW_SIZE,wh},{MPV_RENDER_PARAM_SW_FORMAT,(void*)"bgr0"},
      {MPV_RENDER_PARAM_SW_STRIDE,&stride},{MPV_RENDER_PARAM_SW_POINTER,img.bits()},
      {MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME,&block},{MPV_RENDER_PARAM_INVALID,nullptr}};
    if(api::render_context_render(ctx,params)>=0&&show){
       std::lock_guard<std::mutex> lock(mutex);
       if(epoch==generation){const auto capacity=std::clamp<qsizetype>(12582912/std::max<qsizetype>(1,img.sizeInBytes()),2,12);
          if(pending.size()>=capacity){missed++;pending.pop_front();}
          pending.push_back(std::move(img));}
    }
 }
};

class LiveReel:public QQuickItem {
 Q_OBJECT
 Q_PROPERTY(QVector4D mixState READ mixState NOTIFY changed)
 Q_PROPERTY(QVector2D ratios READ ratios NOTIFY changed)
public:
 Deck decks[2];
 QTimer clock;
 QElapsedTimer elapsed,heartbeat,priming;
 QMetaObject::Connection firstFrame;
 bool warm=true;
 QJsonArray clips;
 QByteArray matte;
 FramePlane* mask=nullptr;
 double expected=0,maxGap=0; int playedFrames=0;
 int drops=0,maskCount=24,channels=1;
 int current=0,active=0,maskFrame=-1,late=0;
 bool paused=false,muted=false,waiting=true,home=false,compact=false,shown=false;
 double position=0,length=0,volume=80,speed=1;
 QVector4D mix; QVector2D previousRatios;
 QString error,title;
 QVector4D mixState()const{return mix;}
 QVector2D ratios()const{
   auto ratio=[](const Deck& d){return d.size.isEmpty()?1.f:float(d.size.width())/d.size.height();};
   return {ratio(decks[0]),ratio(decks[1])};
 }
 LiveReel(){clock.setTimerType(Qt::PreciseTimer);connect(&clock,&QTimer::timeout,this,&LiveReel::tick);}
 Q_INVOKABLE void stop(){
   disconnect(firstFrame);priming.invalidate();warm=true;clock.stop();setVisible(false);shown=false;
   for(auto& d:decks){d.clear();if(d.plane)d.plane->publish(QImage(1,1,QImage::Format_RGB32));}
   if(mask)mask->publish(QImage(1,1,QImage::Format_RGB32));
   clips={};matte.clear();
 }
 double at(int i){return clips[i].toObject()["at"].toDouble();}
 double overlap(int i){return clips[i].toObject()["overlap"].toDouble();}
 void load(int d,int i,double offset=0){
   auto c=clips[i].toObject();
   if(decks[d].ready)drops+=decks[d].dim("frame-drop-count")+decks[d].dim("decoder-frame-drop-count");
   decks[d].load(i,c["path"].toString(),c["start"].toDouble()+offset,speed);
 }
 void seek(double t){
   position=std::clamp(t,0.,std::max(0.,length-.01));
   for(current=0;current+1<clips.size()&&at(current+1)<=position;current++){}
   active=0;waiting=true;
   load(active,current,position-at(current));
   decks[1].run(false,0);decks[1].shot=-1;
   if(current+1<clips.size())load(1,current+1);
   elapsed.restart();
 }
 Q_INVOKABLE bool open(QString json,FramePlane*a,FramePlane*b,FramePlane*m){
   stop();error.clear();
   auto x=QJsonDocument::fromJson(json.toUtf8()).object();
   clips=x["clips"].toArray();if(clips.isEmpty())return false;
   home=x["home"].toBool();compact=x["compact"].toBool();title=x["title"].toString();
   length=x["length"].toDouble();muted=home;paused=false;speed=1;late=0;
   decks[0].plane=a;decks[1].plane=b;mask=m;maskFrame=-1;drops=0;expected=maxGap=playedFrames=0;
   auto fx=x["preset"].toObject();
   maskCount=std::clamp(fx["frames"].toInt(24),24,60);
   channels=fx["kind"].toString()=="overlay"?3:1;
   matte=QByteArray::fromBase64(x["mask"].toString().toLatin1());
   if(!decks[0].init(home,compact)||(clips.size()>1&&!decks[1].init(home,compact))){stop();return false;}
   heartbeat.start();seek(0);clock.start(5);return true;
 }
 Q_INVOKABLE void place(QString json){
   auto r=QJsonDocument::fromJson(json.toUtf8()).array();
   if(!window()||r.size()!=6)return;
   auto web=window()->findChild<QQuickItem*>("m045WebView");
   auto parent=web?web:window()->contentItem();
   if(parentItem()!=parent)setParentItem(parent);
   double scale=parent->width()/std::max(1.,r[5].toDouble());
   setZ(2000);setPosition({r[0].toDouble()*scale,r[1].toDouble()*scale});
   setSize({std::max(1.,r[2].toDouble()*scale),std::max(1.,r[3].toDouble()*scale)});
   shown=r[4].toBool();heartbeat.restart();setVisible(shown&&decks[active].ready);
 }
 void tick(){
   if(heartbeat.elapsed()>12000){stop();return;}
   double dt=elapsed.nsecsElapsed()*1e-9;elapsed.restart();
   for(auto& d:decks){
     const int before=d.frames;
     d.pump();
     if(d.running && d.ready){
       playedFrames+=d.frames-before;
       expected+=dt*d.fps*speed;
       maxGap=std::max(maxGap,dt);
     }
     if(d.shot>=0&&!d.ready&&d.loading.elapsed()>10000){error="Could not decode chapter "+QString::number(d.shot+1);stop();return;}
   }
   if(!decks[active].ready)return;
   setVisible(shown);
   if(warm){
     if(!priming.isValid() && shown && window()){
       priming.start();
       mix=QVector4D(active,0,0,width()/std::max(1.,height()));emit changed();
       firstFrame=connect(window(),&QQuickWindow::frameSwapped,this,[this](){
         disconnect(firstFrame);warm=false;
       },Qt::QueuedConnection);
       window()->update();
     }
     if(!priming.isValid()||priming.elapsed()<900)return;
     disconnect(firstFrame);warm=false;
   }
   if(!waiting&&!paused)position+=dt*speed;
   bool wasWaiting=waiting;waiting=false;
   int other=1-active,next=current+1;
   bool join=next<clips.size()&&position>=at(next);
   double f=0;int effect=0;
   if(join){
     if(!decks[other].ready){
       if(!wasWaiting)late++;
       position=at(next);waiting=true;
     }else{
       effect=clips[next].toObject()["effect"].toInt();
       f=overlap(next)>0?(position-at(next))/overlap(next):1;
       if(f>=1){
         decks[active].run(false,0);
         active=other;other=1-active;current=next;join=false;f=0;effect=0;
         if(current+1<clips.size())load(other,current+1);
       }
     }
   }
   if(position>=length){position=length;paused=true;}
   bool play=!paused&&!waiting;
   double vol=muted?0:volume;
   decks[active].run(play,int(vol*(1-f)));
   decks[other].run(play&&join,int(vol*f));
   if((effect==11||effect==12)&&matte.size()==maskCount*channels*256*144){
     int i=std::clamp(int(f*maskCount),0,maskCount-1);
     if(i!=maskFrame){maskFrame=i;mask->publish(QImage((const uchar*)matte.constData()+i*256*144*channels,256,144,channels==3?QImage::Format_RGB888:QImage::Format_Grayscale8).copy());}
   }
   QVector4D state(active,f,effect,width()/std::max(1.,height()));
   if(state!=mix||previousRatios!=ratios()){mix=state;previousRatios=ratios();emit changed();}
 }
 Q_INVOKABLE QVariantMap control(QString action,double v){
   heartbeat.restart();
   if(!clips.isEmpty()){
     if(action=="toggle"||action=="play"||action=="pause"){
       paused=action=="pause"||(action=="toggle"&&!paused);
       if(!paused&&position>=length)seek(0);
     }
     if(action=="seek_to")seek(v);
     if(action=="seek_fraction")seek(v*length);
     if(action=="seek_by")seek(position+v);
     if(action=="mute")muted=v;
     if(action=="volume")volume=std::clamp(v,0.,100.);
     if(action=="speed"){speed=std::clamp(v,.25,4.);for(auto& d:decks)if(d.h)d.prop("speed",speed);}
   }
   int measured=drops;
   if(action=="metrics")for(auto& d:decks)if(d.ready)measured+=d.dim("frame-drop-count")+d.dim("decoder-frame-drop-count");
   unsigned checksum=0;
   if(action=="frameCheck" && window() && isVisible()){
     QImage image=window()->grabWindow();
     const auto center=mapToScene(QPointF(width()/2,height()/2))*window()->devicePixelRatio();
     for(int y=-48;y<=48;y+=6)for(int x=-48;x<=48;x+=6){
       QPoint p=center.toPoint()+QPoint(x,y);
       if(image.rect().contains(p))checksum=checksum*31+(image.pixel(p)&0xffffff);
     }
   }
   return {{"coalesced",decks[0].missed.load()+decks[1].missed.load()},{"expected",expected},{"played",playedFrames},{"maxGap",maxGap},{"drops",measured},{"checksum",checksum},{"ok",error.isEmpty()},{"error",error},{"file_loaded",decks[active].ready},{"open_pending",waiting&&error.isEmpty()},
    {"paused",paused},{"mute",muted},{"volume",volume},{"position_seconds",position},{"duration_seconds",length},
    {"speed",speed},{"video_name",title},{"late",late},{"chapter",current},{"blend",mix.y()},
    {"frames",decks[0].frames+decks[1].frames},{"width",decks[active].size.width()},{"standby",decks[1-active].ready}};
 }
signals:
 void changed();
};

