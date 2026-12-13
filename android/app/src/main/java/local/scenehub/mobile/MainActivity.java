package local.scenehub.mobile;

import android.app.*;
import android.content.*;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.*;
import android.view.inputmethod.*;
import android.webkit.*;
import android.widget.*;
import java.util.Locale;
import javax.net.ssl.SSLException;

public final class MainActivity extends Screen {
    private WebView library;
    private NativeVideo engine;
    private View full;
    private WebChromeClient.CustomViewCallback callback;
    private ValueCallback<Uri[]> upload;
    private Connection pc;
    private volatile int generation;

    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        signIn(getIntent().getData(),"");
    }
    @Override protected void onNewIntent(Intent intent){
        super.onNewIntent(intent);
        if(pc==null&&intent.getData()!=null)signIn(intent.getData(),"");
    }
    private void signIn(Uri pair,String message){
        setIntent(new Intent(this,MainActivity.class));
        final int attempt=++generation;
        root.removeAllViews();
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);
        LinearLayout page=column();
        page.setPadding(dp(24),dp(26),dp(24),dp(28));
        page.setGravity(Gravity.CENTER_VERTICAL);
        TextView brand=label("  SHIHARFLIX",17,LIGHT,true);
        android.graphics.drawable.Drawable logo=getApplicationInfo().loadIcon(getPackageManager());
        logo.setBounds(0,0,dp(44),dp(44));brand.setCompoundDrawables(logo,null,null,null);
        brand.setGravity(Gravity.CENTER_VERTICAL);brand.setLetterSpacing(.1f);
        put(page,brand,0);
        put(page,label("Connect to local PC",27,Color.WHITE,true),24);
        put(page,label("Start your media server on the PC. Use home Wi-Fi or Tailscale, then scan the QR with your camera or enter the details here.",15,MUTED,false),8);
        int plain=InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        EditText address=field("PC address",plain|InputType.TYPE_TEXT_VARIATION_URI);
        EditText key=field("Pairing key",plain|InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS);
        EditText name=field("PC username",plain);
        EditText password=field("Password",InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_VARIATION_PASSWORD);
        address.setAutofillHints((String[])null);
        key.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        name.setAutofillHints(View.AUTOFILL_HINT_USERNAME);password.setAutofillHints(View.AUTOFILL_HINT_PASSWORD);
        put(page,address,24);put(page,key,10);put(page,name,18);put(page,password,10);
        Pairing saved=Pairing.load(this);
        CheckBox remember=new CheckBox(this);
        remember.setText("Remember this PC on this phone");
        remember.setTextColor(Color.WHITE);remember.setTextSize(14);
        remember.setChecked(saved!=null&&pair==null);
        put(page,remember,6);
        if(saved!=null&&pair==null){
            address.setText(saved.address);
            key.setHint("Using saved key · type to replace");
        }
        String qrPin="",qrHost="",qrKey="";
        if(pair!=null&&"scenehub".equals(pair.getScheme())&&"connect".equals(pair.getAuthority())){
            String host=pair.getQueryParameter("host"),pin=pair.getQueryParameter("pin"),code=pair.getQueryParameter("code");
            if(host!=null&&Connection.valid(host)&&pin!=null&&pin.matches("[a-f0-9]{64}")&&code!=null&&code.matches("[a-f0-9]{8}")){
                qrHost=host;qrPin=pin;qrKey=pin.substring(0,16)+code;
                address.setText(host);key.setText(qrKey.toUpperCase(Locale.ROOT).replaceAll("(.{4})(?!$)","$1 "));
                message="Check that the key matches your PC before signing in.";
            }
        }
        final String fullPin=qrPin,expectedHost=qrHost,expectedKey=qrKey;
        TextView status=label(message,14,LIGHT,false);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        put(page,status,10);
        Button connect=action("Sign in and connect",true,v->{
            String host=address.getText().toString().trim();
            String secret=key.getText().toString().replaceAll("[\\s-]","").toLowerCase(Locale.ROOT);
            String user=name.getText().toString().trim(),pass=password.getText().toString();
            if(!Connection.valid(host)){status.setText("Enter the PC’s home or Tailscale IPv4 address.");return;}
            boolean useSaved=pair==null&&saved!=null&&host.equals(saved.address)&&secret.isEmpty();
            if(!useSaved&&!secret.matches("[a-f0-9]{24}")){status.setText("Enter all six groups of the pairing key.");return;}
            if(user.isEmpty()||pass.isEmpty()){status.setText("Enter your PC account details.");return;}
            String pin=useSaved?saved.pin:host.equals(expectedHost)&&secret.equals(expectedKey)?fullPin:secret.substring(0,16);
            String code=useSaved?saved.code:secret.substring(16);
            boolean store=remember.isChecked();
            getSystemService(InputMethodManager.class).hideSoftInputFromWindow(v.getWindowToken(),0);
            status.setText("Connecting securely…");v.setEnabled(false);
            new Thread(()->{
                try{
                    Connection session=new Connection(host,pin);
                    session.login(code,user,pass);
                    if(attempt==generation&&store&&!new Pairing(host,pin,code).save(this)){
                        runOnUiThread(()->Toast.makeText(this,"PC key could not be saved.",Toast.LENGTH_LONG).show());
                    }
                    if(attempt==generation&&saved!=null&&pair==null&&!store)Pairing.forget(this);
                    runOnUiThread(()->{
                        if(isFinishing()||attempt!=generation){new Thread(session::logout).start();return;}
                        password.setText("");key.setText("");openLibrary(session);
                    });
                }catch(Exception ex){
                    String msg=ex instanceof SSLException?"The PC identity changed. Check the key and phone clock.":
                        ex.getMessage()!=null&&(ex.getMessage().startsWith("Wait two")||ex.getMessage().startsWith("Check the PC")||ex.getMessage().startsWith("Open the media server"))?
                        ex.getMessage():"Can’t reach your PC. Check sharing, Wi-Fi and the PC firewall.";
                    runOnUiThread(()->{status.setText(msg);v.setEnabled(true);});
                }
            },"PC sign-in").start();
        });
        password.setImeOptions(EditorInfo.IME_ACTION_DONE);
        password.setOnEditorActionListener((t,id,e)->{
            if(id!=EditorInfo.IME_ACTION_DONE&&(e==null||e.getKeyCode()!=KeyEvent.KEYCODE_ENTER))return false;
            if(connect.isEnabled()&&(e==null||e.getAction()==KeyEvent.ACTION_DOWN))connect.performClick();
            return true;
        });
        put(page,connect,8);
        if(saved!=null)put(page,action("Forget saved PC",false,v->{
            Pairing.forget(this);signIn(null,"PC pairing removed.");
        }),10);
        put(page,action("On this phone",false,v->startActivity(new Intent(this,LocalPlayer.class))),12);
        TextView tip=label("Choose local videos to play offline.",13,MUTED,false);
        tip.setGravity(Gravity.CENTER);put(page,tip,8);
        scroll.addView(page);
        root.addView(scroll,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        scroll.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,or,ob)->{
            int margin=Math.max(dp(22),(r-l-dp(470))/2);
            if(page.getPaddingLeft()!=margin)page.setPadding(margin,dp(26),margin,dp(28));
        });
    }
    private void openLibrary(Connection session){
        pc=session;
        root.removeAllViews();
        library=new WebView(this);
        library.setBackgroundColor(Color.TRANSPARENT);
        engine=new NativeVideo(this,session,library);
        library.addJavascriptInterface(engine,"SceneHubMedia");
        WebSettings settings=library.getSettings();
        settings.setJavaScriptEnabled(true);settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setSupportMultipleWindows(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(library,false);
        LibraryClient client=new LibraryClient(getAssets(),session,()->runOnUiThread(()->{
            if(session==pc)disconnect("Disconnected. Sign in to reconnect.");
        }));
        library.addJavascriptInterface(client,"SceneHubAndroid");
        library.setWebViewClient(client);
        library.setWebChromeClient(new WebChromeClient(){
            @Override public android.graphics.Bitmap getDefaultVideoPoster(){
                return android.graphics.Bitmap.createBitmap(1,1,android.graphics.Bitmap.Config.ARGB_8888);
            }
            @Override public void onShowCustomView(View view,CustomViewCallback cb){
                if(full!=null||pc!=session){cb.onCustomViewHidden();return;}
                full=view;callback=cb;
                root.addView(view,new FrameLayout.LayoutParams(-1,-1));immersive(true);
            }
            @Override public void onHideCustomView(){exitFull();}
            @Override public boolean onShowFileChooser(WebView web,ValueCallback<Uri[]> result,FileChooserParams params){
                if(upload!=null)upload.onReceiveValue(null);
                upload=result;
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
                i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE,params.getMode()==FileChooserParams.MODE_OPEN_MULTIPLE);
                startActivityForResult(i,15);return true;
            }
        });
        root.addView(library,new FrameLayout.LayoutParams(-1,-1));
        library.loadUrl(session.origin+"/");
    }
    @Override protected void onActivityResult(int req,int res,Intent data){
        super.onActivityResult(req,res,data);
        if(req==15&&upload!=null){
            Uri[] list=WebChromeClient.FileChooserParams.parseResult(res,data);
            if(list!=null)for(Uri item:list)if(item==null||!"content".equals(item.getScheme())){list=null;break;}
            upload.onReceiveValue(list);upload=null;
        }
    }
    private void exitFull(){
        if(full==null)return;
        root.removeView(full);full=null;immersive(false);
        WebChromeClient.CustomViewCallback cb=callback;callback=null;cb.onCustomViewHidden();
    }
    private void release(){
        generation++;
        Connection last=pc;pc=null;
        if(nativeFull)setNativeFull(false);
        exitFull();
        if(upload!=null){upload.onReceiveValue(null);upload=null;}
        if(library!=null){
            root.removeView(library);library.stopLoading();library.removeJavascriptInterface("SceneHubAndroid");
            library.removeJavascriptInterface("SceneHubMedia");
            engine.destroy();engine=null;
            library.destroy();library=null;
        }
        if(last!=null)new Thread(last::logout,"PC sign-out").start();
    }
    private void disconnect(String message){release();signIn(null,message);}
    @Override public void onBackPressed(){
        if(full!=null){exitFull();return;}
        if(nativeFull){setNativeFull(false);return;}
        if(library==null){super.onBackPressed();return;}
        if(library.canGoBack()){library.goBack();return;}
        new AlertDialog.Builder(this).setTitle("Disconnect from this PC?")
            .setPositiveButton("Disconnect",(d,w)->disconnect("Signed out."))
            .setNegativeButton("Stay connected",null).show();
    }
    private boolean nativeFull;
    void setNativeFull(boolean value){
        if(library==null)return;
        nativeFull=value;
        immersive(value);
        library.evaluateJavascript("document.documentElement.classList.toggle('native-full',"+value+")",null);
    }
    @Override protected void onPause(){
        if(library!=null){
            if(engine!=null)engine.pause();
            library.evaluateJavascript("document.querySelectorAll('video,audio').forEach(v=>v.pause())",null);
            library.onPause();
        }
        super.onPause();
    }
    @Override protected void onResume(){super.onResume();if(library!=null)library.onResume();}
    @Override protected void onDestroy(){release();super.onDestroy();}
}
