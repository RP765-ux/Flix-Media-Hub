package local.scenehub.mobile;

import android.content.res.AssetManager;
import android.net.Uri;
import android.util.Base64;
import android.webkit.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import javax.net.ssl.HttpsURLConnection;

/** Only local packaged scripts can use the bridge. Stream responses stay off the UI thread. */
final class LibraryClient extends WebViewClient {
    private final AssetManager assets;
    private final Connection pc;
    private final Runnable disconnect;
    private final Map<String,Body> pending=new LinkedHashMap<>();
    private static final class Body {
        final byte[] bytes;
        final String type,method;
        Body(String method,String type,byte[] bytes){this.bytes=bytes;this.type=type;this.method=method;}
    }
    LibraryClient(AssetManager assets,Connection pc,Runnable disconnect){
        this.assets=assets;this.pc=pc;this.disconnect=disconnect;
    }
    // WebView interception has no API to read the body of a POST. Hand it over once by ID.
    @JavascriptInterface public synchronized String stage(String method,String type,String data){
        if(method==null||!method.matches("POST|PUT|DELETE|PATCH")||type==null||type.length()>512||
                type.contains("\n")||type.contains("\r")||data==null||data.length()>35000000||pending.size()>=64)return "";
        int size=0;
        for(Body item:pending.values())size+=item.bytes.length;
        if(size+data.length()*3L/4>25*1024*1024)return "";
        try{
            String id=UUID.randomUUID().toString();
            pending.put(id,new Body(method,type,Base64.decode(data,Base64.NO_WRAP)));
            return id;
        }catch(IllegalArgumentException error){return "";}
    }
    @JavascriptInterface public synchronized void drop(String id){pending.remove(id);}
    @JavascriptInterface public void disconnect(){disconnect.run();}
    /** WebView can seek the InputStream to the requested file offset even when the
     * PC already returned a 206 starting there. Consume that initial seek virtually.
     * If WebView reads immediately, the first byte is already the right one. */
    private static final class RangeStream extends FilterInputStream {
        private long offset;
        RangeStream(InputStream input,String range){
            super(input);
            if(range!=null&&range.startsWith("bytes ")){
                int dash=range.indexOf('-',6);
                if(dash>6)try{offset=Long.parseLong(range.substring(6,dash));}catch(NumberFormatException ignored){}
            }
        }
        @Override public long skip(long n) throws IOException{
            if(n<=0)return 0;
            if(offset==0)return super.skip(n);
            long virtual=Math.min(n,offset);
            offset-=virtual;
            return virtual;
        }
        @Override public int read()throws IOException{offset=0;return super.read();}
        @Override public int read(byte[] b,int off,int len)throws IOException{
            if(len>0)offset=0;
            return super.read(b,off,len);
        }
    }
    private boolean same(Uri u){return pc.origin.equals(u.getScheme()+"://"+u.getEncodedAuthority());}
    @Override public boolean shouldOverrideUrlLoading(WebView view,WebResourceRequest r){
        return !r.isForMainFrame()||!same(r.getUrl())||!"/".equals(r.getUrl().getEncodedPath());
    }
    private static WebResourceResponse error(int status,String message){
        return new WebResourceResponse("application/json","UTF-8",status,"Unavailable",
            Collections.singletonMap("Cache-Control","no-store"),
            new ByteArrayInputStream(("{\"detail\":\""+message+"\"}").getBytes(StandardCharsets.UTF_8)));
    }
    private WebResourceResponse asset(String path)throws IOException{
        String file="/".equals(path)?"index.html":path.substring(8);
        if(!file.matches("[a-zA-Z0-9_-][a-zA-Z0-9_.-]*\\.(html|js|css|json|png)"))return error(404,"Missing resource");
        String type=file.endsWith(".js")?"application/javascript":file.endsWith(".css")?"text/css":
                    file.endsWith(".png")?"image/png":file.endsWith(".json")?"application/json":"text/html";
        Map<String,String> h=new HashMap<>();
        h.put("X-Content-Type-Options","nosniff");
        h.put("Content-Security-Policy","default-src 'self'; script-src 'self' 'unsafe-inline' blob:; "+
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' data: blob:; "+
            "connect-src 'self' blob:; worker-src 'self' blob:; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'");
        return new WebResourceResponse(type,"UTF-8",200,"OK",h,assets.open("static/"+file));
    }
    @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest r){
        Uri u=r.getUrl();
        if(!same(u))return error(403,"Outside SHIHARFLIX");
        String path=u.getEncodedPath();
        if(path==null||(!r.getMethod().equals("GET")&&!r.getMethod().equals("HEAD")))return error(403,"Unsupported request");
        if(path.equals("/")||path.startsWith("/static/")){
            try{return asset(path);}catch(IOException ex){return error(404,"Missing resource");}
        }
        if(r.isForMainFrame()||!path.startsWith("/api/"))return error(403,"Unavailable");
        String method=r.getMethod(),type=null;
        byte[] bytes=null;
        for(Map.Entry<String,String> pair:r.getRequestHeaders().entrySet()){
            if(pair.getKey().equalsIgnoreCase("X-SceneHub-Body")){
                Body b;
                synchronized(this){b=pending.remove(pair.getValue());}
                if(b==null)return error(400,"Expired request");
                method=b.method;type=b.type;bytes=b.bytes;
            }
        }
        try{
            String url=path+(u.getEncodedQuery()==null?"":"?"+u.getEncodedQuery());
            final HttpsURLConnection c=pc.open(url,method,type,bytes,r.getRequestHeaders());
            boolean handedOff=false;
            try{
                int code=c.getResponseCode();
                if(code==401||path.equals("/api/auth/logout"))disconnect.run();
                if(code<200||code>=600||(code>=300&&code<400))return error(502,"Unexpected PC response");
                Map<String,String> headers=new HashMap<>();
                for(String key:new String[]{"Content-Type","Content-Length","Content-Range","Accept-Ranges","Content-Encoding"}){
                    String value=c.getHeaderField(key);if(value!=null)headers.put(key,value);
                }
                headers.put("Cache-Control","no-store");
                headers.put("X-Content-Type-Options","nosniff");
                String mime=headers.get("Content-Type");
                mime=mime==null?"application/octet-stream":mime.split(";")[0];
                String charset=mime.startsWith("text/")||mime.contains("json")?"UTF-8":null;
                InputStream input=code>=400?c.getErrorStream():c.getInputStream();
                if(input==null)input=new ByteArrayInputStream(new byte[0]);
                if(code==206)input=new RangeStream(input,headers.get("Content-Range"));
                InputStream stream=new FilterInputStream(input){
                    @Override public void close() throws IOException{try{super.close();}finally{c.disconnect();}}
                };
                WebResourceResponse res=new WebResourceResponse(mime,charset,code,code==206?"Partial Content":
                        code<300?"OK":"Request failed",headers,stream);
                handedOff=true;
                return res;
            }finally{if(!handedOff)c.disconnect();}
        }catch(IOException e){return error(503,"Check Wi-Fi and PC sharing. Reconnect if sharing restarted.");}
    }
}
