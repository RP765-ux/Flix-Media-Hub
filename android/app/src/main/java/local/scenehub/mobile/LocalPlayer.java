package local.scenehub.mobile;

import android.content.*;
import android.database.Cursor;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import org.json.JSONArray;

/** Personal queue of documents explicitly picked on this phone. */
public final class LocalPlayer extends Screen {
    private final ArrayList<Uri> files=new ArrayList<>(),shown=new ArrayList<>(),queue=new ArrayList<>();
    private SharedPreferences prefs;
    private ArrayAdapter<String> adapter;
    private VideoView video;
    private Uri current;
    private boolean onlyStars,prepared;
    private int index;
    private String filter="";
    private Button stars,star;
    private TextView empty;
    private String title(Uri u){return prefs.getString("title"+u,u.getLastPathSegment());}
    private boolean saved(Uri u){return prefs.getBoolean("star"+u,false);}
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        prefs=getSharedPreferences("local",MODE_PRIVATE);
        try{
            JSONArray a=new JSONArray(prefs.getString("files","[]"));
            for(int i=0;i<a.length();i++)files.add(Uri.parse(a.getString(i)));
        }catch(Exception ignored){}
        browse();
    }
    private void render(){
        adapter.clear();shown.clear();
        for(Uri u:files){
            String name=title(u);
            if((onlyStars&&!saved(u))||!name.toLowerCase(Locale.ROOT).contains(filter.toLowerCase(Locale.ROOT)))continue;
            shown.add(u);int secs=prefs.getInt("time"+u,0)/1000;
            adapter.add((saved(u)?"★  ":"")+name+(secs>0?String.format(Locale.ROOT,"   ·   %d:%02d",secs/60,secs%60):""));
        }
        empty.setVisibility(shown.isEmpty()?View.VISIBLE:View.GONE);
        empty.setText(files.isEmpty()?"Choose videos to start your offline library.":"No videos match this filter.");
    }
    private void browse(){
        stop();immersive(false);root.removeAllViews();
        LinearLayout page=column();page.setPadding(dp(16),dp(10),dp(16),0);
        LinearLayout top=new LinearLayout(this);top.setGravity(Gravity.CENTER_VERTICAL);
        top.addView(action("‹  PC",false,v->finish()),dp(70),dp(46));
        TextView title=label("   On this phone",22,Color.WHITE,true);
        top.addView(title,new LinearLayout.LayoutParams(0,-2,1));
        put(page,top,2);
        EditText search=field("Search videos",InputType.TYPE_CLASS_TEXT);search.setText(filter);
        put(page,search,14);
        LinearLayout row=new LinearLayout(this);
        stars=action(onlyStars?"★ Saved":"All videos",false,v->{onlyStars=!onlyStars;stars.setText(onlyStars?"★ Saved":"All videos");render();});
        row.addView(stars,new LinearLayout.LayoutParams(0,dp(48),1));
        row.addView(action("Shuffle",false,v->{
            if(shown.isEmpty())return;
            queue.clear();queue.addAll(shown);Collections.shuffle(queue);play(0);
        }),new LinearLayout.LayoutParams(0,dp(48),1));
        row.addView(action("+ Add",true,v->pick()),new LinearLayout.LayoutParams(0,dp(48),1));
        put(page,row,10);
        put(page,label("Tap a video to play. Hold to remove it from this list.",13,MUTED,false),12);
        empty=label("",16,Color.WHITE,false);put(page,empty,14);
        ListView list=new ListView(this);
        adapter=new ArrayAdapter<>(this,android.R.layout.simple_list_item_1);
        list.setAdapter(adapter);
        list.setOnItemClickListener((parent,v,i,id)->{queue.clear();queue.addAll(shown);play(i);});
        list.setOnItemLongClickListener((parent,v,i,id)->{
            Uri u=shown.get(i);
            new android.app.AlertDialog.Builder(this).setTitle("Remove from SHIHARFLIX?").setMessage("The video stays on your phone.")
                .setPositiveButton("Remove",(d,w)->{
                    files.remove(u);
                    try{getContentResolver().releasePersistableUriPermission(u,Intent.FLAG_GRANT_READ_URI_PERMISSION);}catch(SecurityException ignored){}
                    prefs.edit().remove("time"+u).remove("star"+u).remove("title"+u).putString("files",new JSONArray(files).toString()).apply();
                    render();
                }).setNegativeButton("Cancel",null).show();
            return true;
        });
        page.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){filter=s.toString();render();}
            public void afterTextChanged(Editable text){}
        });
        root.addView(page);render();
    }
    private void pick(){
        startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType("video/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION),10);
    }
    @Override protected void onActivityResult(int req,int result,Intent data){
        super.onActivityResult(req,result,data);
        if(req!=10||result!=RESULT_OK||data==null)return;
        ArrayList<Uri> selected=new ArrayList<>();
        ClipData clips=data.getClipData();
        if(clips==null)selected.add(data.getData());
        else for(int i=0;i<clips.getItemCount();i++)selected.add(clips.getItemAt(i).getUri());
        new Thread(()->{
            Set<Uri> accepted=new LinkedHashSet<>();
            for(Uri u:selected){
                if(u==null||!"content".equals(u.getScheme()))continue;
                try{
                    getContentResolver().takePersistableUriPermission(u,Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    try(Cursor c=getContentResolver().query(u,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)){
                        if(c!=null&&c.moveToFirst())prefs.edit().putString("title"+u,c.getString(0)).apply();
                    }
                    accepted.add(u);
                }catch(RuntimeException ignored){}
            }
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed())return;
                for(Uri u:accepted)if(!files.contains(u))files.add(u);
                prefs.edit().putString("files",new JSONArray(files).toString()).apply();
                if(accepted.isEmpty())Toast.makeText(this,"Choose a video stored on this phone.",Toast.LENGTH_LONG).show();
                if(video==null){onlyStars=false;filter="";browse();}
            });
        },"Video picker").start();
    }
    private void save(){
        if(prepared&&video!=null)prefs.edit().putInt("time"+current,video.getCurrentPosition()).apply();
    }
    private void stop(){
        if(video==null)return;
        save();prepared=false;
        video.stopPlayback();video=null;
    }
    private void play(int pos){
        if(pos<0||pos>=queue.size())return;
        stop();index=pos;current=queue.get(index);
        root.removeAllViews();immersive(true);
        LinearLayout stage=column();stage.setBackgroundColor(Color.BLACK);
        LinearLayout bar=new LinearLayout(this);bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.addView(action("‹  List",false,v->browse()),dp(70),dp(48));
        TextView name=label("  "+title(current),15,Color.WHITE,true);
        name.setSingleLine();name.setEllipsize(TextUtils.TruncateAt.END);
        bar.addView(name,new LinearLayout.LayoutParams(0,-2,1));
        star=action(saved(current)?"★":"☆",false,v->{
            prefs.edit().putBoolean("star"+current,!saved(current)).apply();star.setText(saved(current)?"★":"☆");
        });
        star.setContentDescription("Toggle favourite");
        bar.addView(star,dp(52),dp(48));
        bar.addView(action("‹‹",false,v->play(index-1)),dp(52),dp(48));
        bar.addView(action("››",false,v->play(index+1)),dp(52),dp(48));
        put(stage,bar,0);
        FrameLayout area=new FrameLayout(this);
        VideoView player=video=new VideoView(this);
        area.addView(player,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        stage.addView(area,new LinearLayout.LayoutParams(-1,0,1));root.addView(stage);
        MediaController controls=new MediaController(this);player.setMediaController(controls);
        player.setOnPreparedListener(mp->{
            if(video!=player)return;
            prepared=true;int resume=prefs.getInt("time"+current,0);
            if(resume>0&&resume+1500<mp.getDuration())player.seekTo(resume);
        });
        player.setOnCompletionListener(mp->{
            if(video!=player)return;
            prepared=false;prefs.edit().remove("time"+current).apply();
            if(index+1<queue.size())play(index+1);else browse();
        });
        player.setOnErrorListener((mp,a,b)->{
            if(video==player){prepared=false;Toast.makeText(this,"This video is unavailable or unsupported on this device.",Toast.LENGTH_LONG).show();browse();}
            return true;
        });
        player.setVideoURI(current);player.start();
    }
    @Override public void onBackPressed(){if(video!=null)browse();else finish();}
    @Override protected void onPause(){if(video!=null){video.pause();save();}super.onPause();}
    @Override protected void onDestroy(){stop();super.onDestroy();}
}
