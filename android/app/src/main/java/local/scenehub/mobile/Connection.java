package local.scenehub.mobile;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.*;
import java.util.Locale;
import java.util.Map;
import javax.net.ssl.*;
import org.json.JSONObject;

/** One PC session. The account password never enters the WebView. */
final class Connection {
    private final String host, pin;
    private final SSLSocketFactory tls;
    private volatile String session;
    String origin;
    private static String hex(byte[] bytes) {
        StringBuilder s = new StringBuilder();
        for (byte b:bytes) s.append(String.format(Locale.ROOT,"%02x",b&255));
        return s.toString();
    }
    static boolean valid(String host) {
        String[] pieces=host.split("\\.",-1);
        if(pieces.length!=4)return false;
        for(String piece:pieces)
            if (!piece.matches("0|[1-9][0-9]{0,2}") || Integer.parseInt(piece)>255) return false;
        int a=Integer.parseInt(pieces[0]), b=Integer.parseInt(pieces[1]);
        return a==10 || (a==192 && b==168) || (a==172 && b>=16 && b<=31)
            || (a==100 && b>=64 && b<=127);
    }
    Connection(String ip,String fingerprint) throws GeneralSecurityException {
        if(!valid(ip)||!fingerprint.matches("([a-f0-9]{16}|[a-f0-9]{64})"))throw new IllegalArgumentException();
        host=ip;pin=fingerprint;
        SSLContext context=SSLContext.getInstance("TLS");
        context.init(null,new TrustManager[]{new X509TrustManager(){
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
            public void checkClientTrusted(X509Certificate[] chain,String type) throws CertificateException {throw new CertificateException();}
            public void checkServerTrusted(X509Certificate[] chain,String type) throws CertificateException {
                if(chain==null||chain.length!=1)throw new CertificateException("Unexpected certificate");
                chain[0].checkValidity();
                try {
                    String actual=hex(MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded()));
                    if(!MessageDigest.isEqual(pin.getBytes(StandardCharsets.US_ASCII),
                            actual.substring(0,pin.length()).getBytes(StandardCharsets.US_ASCII)))
                        throw new CertificateException("Pairing key changed");
                } catch(NoSuchAlgorithmException e){throw new CertificateException(e);}
            }
        }},null);
        tls=context.getSocketFactory();
    }
    HttpsURLConnection open(String path,String method,String type,byte[] body,Map<String,String> headers) throws IOException {
        if(!path.startsWith("/api/")&&!path.equals("/connect"))throw new IOException("Not a SHIHARFLIX request");
        URL url=new URL("https://"+host+":8444"+path);
        if(!host.equals(url.getHost()) || url.getPort()!=8444)throw new IOException();
        HttpsURLConnection c=(HttpsURLConnection)url.openConnection(Proxy.NO_PROXY);
        c.setSSLSocketFactory(tls);
        c.setInstanceFollowRedirects(false);
        c.setRequestMethod(method);
        c.setConnectTimeout(8000);
        c.setReadTimeout(path.equals("/connect")?15000:120000);
        c.setUseCaches(false);
        c.setRequestProperty("Accept-Encoding","identity");
        if(session!=null)c.setRequestProperty("Authorization","Bearer "+session);
        if(headers!=null)for(Map.Entry<String,String> e:headers.entrySet())
            if(e.getKey().equalsIgnoreCase("Range")||e.getKey().equalsIgnoreCase("If-Range"))
                c.setRequestProperty(e.getKey(),e.getValue());
        if(body!=null){
            if(type!=null&&!type.isEmpty())c.setRequestProperty("Content-Type",type);
            c.setDoOutput(true);
            c.setFixedLengthStreamingMode(body.length);
            try(OutputStream stream=c.getOutputStream()){stream.write(body);}
        }
        return c;
    }
    void login(String code,String username,String password) throws Exception {
        byte[] body=new JSONObject().put("code",code).put("username",username).put("password",password)
                .toString().getBytes(StandardCharsets.UTF_8);
        HttpsURLConnection c=open("/connect","POST","application/json",body,null);
        try {
            int status=c.getResponseCode();
            if(status==429)throw new IOException("Wait two seconds before trying again.");
            if(status==401)throw new IOException("Check the PC pairing key, username and password.");
            if(status!=200)throw new IOException("Open the media server on the PC and check sharing.");
            ByteArrayOutputStream b=new ByteArrayOutputStream();
            try(InputStream in=c.getInputStream()){
                byte[] buf=new byte[1024];int n;
                while((n=in.read(buf))!=-1){if(b.size()+n>8192)throw new IOException();b.write(buf,0,n);}
            }
            JSONObject reply=new JSONObject(b.toString("UTF-8"));
            session=reply.getString("session");
            origin="https://s"+hex(MessageDigest.getInstance("SHA-256").digest(
                    (host+"\n"+reply.getString("username")).getBytes(StandardCharsets.UTF_8))).substring(0,24)+".invalid";
        } finally { c.disconnect(); }
    }
    void logout(){
        try{
            HttpsURLConnection c=open("/api/auth/logout","POST","application/json",new byte[]{123,125},null);
            try{c.getResponseCode();}finally{c.disconnect();}
        }catch(Exception ignored){}
        session=null;
    }
}
