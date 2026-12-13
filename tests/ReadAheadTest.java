package local.scenehub.mobile;

import java.io.*;
import java.net.*;
import java.util.Random;
import java.util.concurrent.atomic.*;

public class ReadAheadTest {
    static final long SIZE=88L*1024*1024+57;
    static byte value(long p){return (byte)((p*31)^(p>>>16));}
    static AtomicInteger calls=new AtomicInteger();
    static volatile boolean offline;
    static HttpURLConnection range(long start,long end)throws IOException{
        calls.incrementAndGet();
        if(offline)throw new IOException("offline");
        return new HttpURLConnection(new URL("http://localhost/fixture")){
            public boolean usingProxy(){return false;}
            public void connect(){}
            public void disconnect(){}
            public int getResponseCode(){return 206;}
            public String getHeaderField(String n){return "bytes "+start+"-"+end+"/"+SIZE;}
            public InputStream getInputStream(){
                byte[] a=new byte[(int)(end-start+1)];
                for(int i=0;i<a.length;i++)a[i]=value(start+i);
                return new ByteArrayInputStream(a);
            }
        };
    }
    static void check(MediaSource source,long position)throws Exception{
        byte[] b=new byte[5600];
        int n=source.read(position,b,2,b.length-2);
        if(position>=SIZE){if(n!=-1)throw new AssertionError();return;}
        if(n<=0)throw new AssertionError();
        for(int i=0;i<n;i++)if(b[i+2]!=value(position+i))throw new AssertionError("wrong byte at "+(position+i));
    }
    public static void main(String[]args)throws Exception{
        DirectPlay direct=new DirectPlay(ReadAheadTest::range);
        if(calls.get()!=0)throw new AssertionError("eager read");
        check(direct,0);check(direct,5598);Thread.sleep(100);
        if(calls.get()!=1||direct.aheadBytes()!=0)throw new AssertionError("prefetched");
        check(direct,9876543);check(direct,SIZE-1);check(direct,SIZE);direct.close();
        try{direct.size();throw new AssertionError("read after close");}catch(IOException expected){}
        System.out.println("Direct Play, no speculative requests, seek and close passed");
        File temp=File.createTempFile("sh-test-",".tmp");
        try(RandomAccessFile file=new RandomAccessFile(temp,"rw");ReadAhead s=new ReadAhead(file,ReadAheadTest::range)){
            if(s.size()!=SIZE)throw new AssertionError();
            s.setDuration(110000);
            check(s,0);
            for(int i=0;i<200&&s.aheadBytes()<14*1024*1024;i++)Thread.sleep(15);
            if(s.aheadBytes()<14*1024*1024)throw new AssertionError("prefetch missing");
            offline=true;
            for(int i=0;i<14*1024*1024;i+=65536)check(s,i);
            offline=false;
            System.out.println("Read 14 MiB of cached offsets offline");
            Random rand=new Random(177);
            for(int i=0;i<120;i++)check(s,rand.nextInt((int)SIZE));
            check(s,SIZE-2);check(s,SIZE);check(s,1);
            if(file.length()>24*1024*1024)throw new AssertionError("limit exceeded");
            s.close();
            if(file.getChannel().isOpen()||s.aheadBytes()!=0)throw new AssertionError("open buffer");
            System.out.println("120 random seeks, EOF, wraparound, 24 MiB capacity and close passed");
        }finally{temp.delete();}
    }
}
