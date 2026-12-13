package local.scenehub.mobile;

import android.graphics.*;
import android.media.*;
import android.os.*;
import android.view.*;
import android.webkit.*;
import android.widget.FrameLayout;
import java.io.*;
import java.util.Collections;
import java.util.regex.Pattern;

/** One decoder for the visible PC stream. The packaged UI retains its existing controls. */
final class NativeVideo implements TextureView.SurfaceTextureListener {
    private final MainActivity host;
    private final Connection pc;
    private final WebView web;
    private final FrameLayout canvas;
    private final TextureView texture;
    private final HandlerThread thread=new HandlerThread("SceneHub decoder");
    private final Handler worker;
    private volatile boolean destroyed;
    private volatile int visible;
    private int vw,vh;
    private Surface surface;
    private volatile Session playing;
    private volatile long frames;
    private static final Pattern SOURCE=Pattern.compile(
        "/api/scenes/[0-9]+/(stream|clip-transcode/[0-9]+p/[a-zA-Z0-9_.-]+\\.mp4)(\\?[^#\\s]*)?");
    NativeVideo(MainActivity host,Connection pc,WebView web){
        this.host=host;this.pc=pc;this.web=web;
        canvas=new FrameLayout(host);
        canvas.setBackgroundColor(Color.BLACK);
        canvas.setVisibility(View.INVISIBLE);
        texture=new TextureView(host);
        texture.setSurfaceTextureListener(this);
        canvas.addView(texture,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        host.root.addView(canvas,new FrameLayout.LayoutParams(1,1));
        thread.start();
        worker=new Handler(thread.getLooper());
    }
    private void ui(Runnable r){host.runOnUiThread(()->{if(!destroyed)r.run();});}
    private void event(int id,String what,long a,long b,long c){
        ui(()->web.evaluateJavascript("window.shMediaEvent?.("+id+",'"+what+"',"+a+","+b+","+c+")",null));
    }
    @JavascriptInterface public void fullscreen(int id,boolean enabled){
        if(id==visible)ui(()->host.setNativeFull(enabled));
    }
    private void layoutVideo(){
        int width=canvas.getWidth(),height=canvas.getHeight();
        if(width<1||height<1||vw<1||vh<1)return;
        double scale=Math.min(width/(double)vw,height/(double)vh);
        texture.setLayoutParams(new FrameLayout.LayoutParams(Math.max(1,(int)Math.round(vw*scale)),
            Math.max(1,(int)Math.round(vh*scale)),Gravity.CENTER));
    }
    @JavascriptInterface public void place(int id,double left,double top,double width,double height,double viewport){
        if(id!=visible||!Double.isFinite(viewport)||viewport<1)return;
        ui(()->{
            if(id!=visible)return;
            double scale=web.getWidth()/viewport;
            if(!(width>0&&height>0&&width*scale<16000&&height*scale<16000)){
                canvas.setVisibility(View.INVISIBLE);return;
            }
            FrameLayout.LayoutParams p=new FrameLayout.LayoutParams(Math.max(1,(int)Math.round(width*scale)),Math.max(1,(int)Math.round(height*scale)));
            p.leftMargin=(int)Math.round(left*scale);
            p.topMargin=(int)Math.round(top*scale);
            canvas.setLayoutParams(p);
            canvas.setVisibility(View.VISIBLE);
            canvas.post(this::layoutVideo);
        });
    }
    @JavascriptInterface public void load(int id,String path,boolean temporary){
        if(destroyed||id<=0||path==null||path.length()>2048||!SOURCE.matcher(path).matches()||path.contains("..")){
            event(id,"error",4,0,0);return;
        }
        cancelReads();
        visible=id;
        worker.post(()->{
            if(destroyed||visible!=id)return;
            clear();
            playing=new Session(id,path,temporary);
            playing.prepare();
        });
    }
    @JavascriptInterface public void command(int id,String op,double value){
        if(destroyed||id!=visible||op==null||!Double.isFinite(value))return;
        if(op.equals("stop")){
            visible=0;
            cancelReads();
            ui(()->{if(visible==0){canvas.setVisibility(View.INVISIBLE);canvas.setKeepScreenOn(false);}});
            worker.post(()->{if(playing!=null&&playing.id==id)clear();});
            return;
        }
        worker.post(()->{
            Session s=playing;
            if(s==null||s.id!=id||destroyed)return;
            try{
                switch(op){
                    case "play":s.wants=true;s.start();break;
                    case "pause":s.pause();break;
                    case "volume":s.volume=(float)Math.max(0,Math.min(1,value));s.sound();break;
                    case "rate":s.speed=(float)Math.max(.25,Math.min(3,value));s.rate();break;
                    case "seek":
                        s.seek=Math.max(0,(long)value);
                        s.seekNow();break;
                }
            }catch(IllegalStateException e){s.fail();}
        });
    }
    private void clear(){
        Session old=playing;playing=null;
        if(old!=null)old.close();
    }
    private void cancelReads(){
        Session active=playing;
        if(active!=null&&active.buffer!=null)active.buffer.close();
    }
    void pause(){
        worker.post(()->{if(playing!=null)playing.pause();});
    }
    void destroy(){
        destroyed=true;visible=0;
        cancelReads();
        texture.setSurfaceTextureListener(null);
        host.root.removeView(canvas);
        worker.post(()->{
            clear();
            if(surface!=null){surface.release();surface=null;}
            thread.quitSafely();
        });
    }
    @Override public void onSurfaceTextureAvailable(SurfaceTexture t,int w,int h){
        Surface next=new Surface(t);
        worker.post(()->{
            if(surface!=null)surface.release();
            surface=next;
            if(playing!=null){
                if(playing.player==null)playing.prepare();
                else playing.player.setSurface(next);
            }
        });
    }
    @Override public boolean onSurfaceTextureDestroyed(SurfaceTexture t){
        worker.post(()->{
            if(playing!=null&&playing.player!=null)playing.player.setSurface(null);
            if(surface!=null){surface.release();surface=null;}
        });
        return true;
    }
    @Override public void onSurfaceTextureSizeChanged(SurfaceTexture t,int w,int h){}
    @Override public void onSurfaceTextureUpdated(SurfaceTexture t){frames++;}

    private final class Session {
        final int id;
        final String path;
        MediaPlayer player;
        volatile MediaSource buffer;
        long baseFrame,durationMs;
        boolean ready,wants,seeking;
        long seek=-1;
        float speed=1,volume=1;
        final boolean temporary;
        Session(int id,String path,boolean temporary){this.temporary=temporary;this.id=id;this.path=path;}
        boolean live(){return !destroyed&&playing==this&&visible==id;}
        void prepare(){
            if(surface==null||!live())return;
            try{
                baseFrame=frames;
                ReadAhead.Transport ranges=(a,b)->pc.open(path,"GET",null,null,
                    Collections.singletonMap("Range","bytes="+a+"-"+b));
                buffer=temporary?new ReadAhead(host.getCacheDir(),ranges):new DirectPlay(ranges);
                player=new MediaPlayer();
                player.setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(AudioAttributes.CONTENT_TYPE_MOVIE).build());
                player.setSurface(surface);
                player.setOnErrorListener((m,what,extra)->{fail();return true;});
                player.setOnPreparedListener(m->{
                    if(!live())return;
                    ready=true;
                    int duration=m.getDuration(),w=m.getVideoWidth(),h=m.getVideoHeight();
                    if(duration<=0||w<=0||h<=0){fail();return;}
                    buffer.setDuration(duration);
                    durationMs=duration;
                    ui(()->{if(visible==id){vw=w;vh=h;layoutVideo();}});
                    event(id,"ready",duration,w,h);
                    sound();seekNow();start();
                });
                player.setOnSeekCompleteListener(m->{
                    if(!live())return;
                    seeking=false;
                    if(seek>=0){seekNow();return;}
                    event(id,"seeked",m.getCurrentPosition(),0,0);
                    start();
                });
                player.setOnInfoListener((m,what,extra)->{
                    if(live()&&what==MediaPlayer.MEDIA_INFO_BUFFERING_START)event(id,"waiting",0,0,0);
                    if(live()&&what==MediaPlayer.MEDIA_INFO_BUFFERING_END&&wants)event(id,"playing",0,0,0);
                    return false;
                });
                player.setOnCompletionListener(m->{
                    if(!live())return;
                    wants=false;awake(false);worker.removeCallbacks(clock);
                    event(id,"ended",m.getDuration(),0,0);
                });
                player.setDataSource(new MediaDataSource(){
                    @Override public synchronized int readAt(long pos,byte[] b,int off,int count)throws IOException{
                        return buffer.read(pos,b,off,count);
                    }
                    @Override public long getSize()throws IOException{return buffer.size();}
                    @Override public void close(){buffer.close();}
                });
                player.prepareAsync();
            }catch(Exception e){fail();}
        }
        void sound(){if(ready)player.setVolume(volume,volume);}
        void rate(){
            if(!ready||!wants||!player.isPlaying())return;
            try{player.setPlaybackParams(player.getPlaybackParams().setSpeed(speed));}
            catch(IllegalArgumentException ignored){}
        }
        void awake(boolean on){ui(()->{if(id==visible||visible==0)canvas.setKeepScreenOn(on);});}
        void seekNow(){
            if(!ready||seek<0||seeking)return;
            long point=Math.min(seek,player.getDuration()-1);
            seek=-1;seeking=true;
            player.seekTo(point,MediaPlayer.SEEK_CLOSEST);
        }
        void start(){
            if(!live()||!ready||!wants||seeking)return;
            player.start();sound();rate();awake(true);
            event(id,"playing",player.getCurrentPosition(),0,0);
            worker.removeCallbacks(clock);worker.post(clock);
        }
        void pause(){
            wants=false;worker.removeCallbacks(clock);awake(false);
            if(ready)try{
                if(player.isPlaying())player.pause();
                event(id,"paused",player.getCurrentPosition(),0,0);
            }catch(IllegalStateException ignored){}
        }
        final Runnable clock=new Runnable(){
            @Override public void run(){
                if(!live()||!ready||!wants)return;
                try{
                    if(!seeking)event(id,"time",player.getCurrentPosition(),
                        temporary?(long)(buffer.aheadBytes()*(double)durationMs/buffer.size()):0,frames-baseFrame);
                    worker.postDelayed(this,200);
                }catch(Exception e){fail();}
            }
        };
        void fail(){
            if(!live())return;
            event(id,"error",3,0,0);clear();
        }
        void close(){
            ready=false;wants=false;worker.removeCallbacks(clock);awake(false);
            if(buffer!=null)buffer.close();
            if(player!=null)player.release();
        }
    }
}
