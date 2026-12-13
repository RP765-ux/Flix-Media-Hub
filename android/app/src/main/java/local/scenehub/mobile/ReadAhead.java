package local.scenehub.mobile;

import java.io.*;
import java.net.HttpURLConnection;
import java.util.Arrays;
import java.util.regex.*;

/** Random-access stream with an 18-second rolling, private, unlinked cache. */
final class ReadAhead implements MediaSource {
    interface Transport { HttpURLConnection fetch(long first,long last)throws IOException; }
    static final int BLOCK=256*1024, SLOTS=96;
    private static final Pattern CONTENT=Pattern.compile("bytes ([0-9]+)-([0-9]+)/([0-9]+)");
    private final RandomAccessFile cache;
    private final long[] slots=new long[SLOTS];
    private final Transport transport;
    private final Thread worker;
    private volatile HttpURLConnection socket;
    private volatile boolean closed;
    private long size=-1, cursor, demand=-1;
    private int ahead=3;
    private IOException failure;

    private static RandomAccessFile privateBuffer(File directory)throws IOException{
        File name=File.createTempFile("sh-buffer-",".tmp",directory);
        RandomAccessFile cache=new RandomAccessFile(name,"rw");
        // Android/Linux keeps this file descriptor valid only until close or process exit.
        if(!name.delete()){cache.close();throw new IOException("Could not create a private buffer");}
        return cache;
    }
    ReadAhead(File directory,Transport transport)throws IOException{
        this(privateBuffer(directory),transport);
    }
    ReadAhead(RandomAccessFile cache,Transport transport){
        this.transport=transport;
        this.cache=cache;
        Arrays.fill(slots,-1);
        worker=new Thread(this::loop,"SceneHub read-ahead");
        worker.setDaemon(true);
        worker.start();
    }
    public synchronized void setDuration(long millis){
        if(size<=0||millis<=0)return;
        ahead=(int)Math.max(3,Math.min(SLOTS-3,Math.ceil(size*(18000d/millis)/BLOCK)));
        notifyAll();
    }
    private void awaitData()throws IOException{
        if(closed)throw new IOException("Stream closed");
        if(failure!=null)throw failure;
        try{wait();}catch(InterruptedException e){Thread.currentThread().interrupt();throw new InterruptedIOException();}
    }
    public synchronized long size()throws IOException{
        while(size<0)awaitData();
        return size;
    }
    private boolean have(long index){return index>=0&&slots[(int)(index%SLOTS)]==index;}
    private long lastBlock(){return size<0?0:(size-1)/BLOCK;}
    private long wanted(){
        if(demand>=0&&!have(demand))return demand;
        long end=Math.min(lastBlock(),cursor+ahead-1);
        for(long b=cursor;b<=end;b++)if(!have(b))return b;
        return -1;
    }
    public synchronized int read(long pos,byte[] dst,int off,int length)throws IOException{
        if(closed)throw new IOException("Stream closed");
        if(pos<0||off<0||length<0||off>dst.length-length)throw new IOException("Invalid range");
        if(length==0)return 0;
        if(pos>=size())return -1;
        long block=pos/BLOCK;
        int delta=(int)(pos%BLOCK);
        cursor=block;
        while(!have(block)){
            demand=block;
            notifyAll();
            awaitData();
        }
        demand=-1;
        notifyAll();
        int n=(int)Math.min(Math.min(length,BLOCK-delta),size-pos);
        cache.seek((block%SLOTS)*BLOCK+delta);
        cache.readFully(dst,off,n);
        return n;
    }
    public synchronized long aheadBytes(){
        if(closed||size<0)return 0;
        long i=cursor;
        while(have(i))i++;
        return Math.max(0,Math.min(size,i*BLOCK)-cursor*BLOCK);
    }
    public synchronized boolean stopped(){return closed;}
    private void loop(){
        byte[] bytes=new byte[BLOCK];
        try{
            while(!closed){
                long first,last;
                synchronized(this){
                    while(!closed&&wanted()<0)wait();
                    if(closed)break;
                    first=wanted();
                    last=Math.min(first+3,Math.min(lastBlock(),cursor+ahead-1));
                    if(size<0)last=first;
                    if(last<first)last=first;
                    for(long b=first+1;b<=last;b++)if(have(b)){last=b-1;break;}
                }
                try{fill(first,last,bytes);}
                catch(IOException ex){
                    if(closed)return;
                    // One bounded retry. A seek supersedes an old speculative read.
                    Thread.sleep(200);
                    synchronized(this){if(wanted()!=first)continue;}
                    fill(first,last,bytes);
                }
            }
        }catch(InterruptedException ignored){Thread.currentThread().interrupt();}
        catch(Exception ex){
            synchronized(this){if(!closed)failure=new IOException("Cannot read PC video",ex);notifyAll();}
        }
    }
    private void fill(long first,long last,byte[] buf)throws IOException{
        long start=first*BLOCK,end=(last+1)*BLOCK-1;
        synchronized(this){if(size>0)end=Math.min(end,size-1);}
        HttpURLConnection c=transport.fetch(start,end);
        socket=c;
        try{
            if(closed)return;
            c.setReadTimeout(12000);
            if(c.getResponseCode()!=206)throw new IOException("Server does not support byte ranges");
            String range=c.getHeaderField("Content-Range");
            Matcher m=CONTENT.matcher(range==null?"":range);
            if(!m.matches())throw new IOException("Missing byte range");
            long total=Long.parseLong(m.group(3));
            if(total<=start||Long.parseLong(m.group(1))!=start||Long.parseLong(m.group(2))!=Math.min(end,total-1))
                throw new IOException("Wrong range");
            synchronized(this){
                if(size!=-1&&size!=total)throw new IOException("Media changed");
                size=total;notifyAll();
            }
            try(DataInputStream in=new DataInputStream(new BufferedInputStream(c.getInputStream(),65536))){
                for(long b=first;b<=last&&b*BLOCK<total;b++){
                    int length=(int)Math.min(BLOCK,total-b*BLOCK);
                    in.readFully(buf,0,length);
                    synchronized(this){
                        if(closed)return;
                        int slot=(int)(b%SLOTS);
                        // MP4/MKV probes often jump to the footer and right back.
                        // Retain bytes already received unless they displace the live window.
                        if(b!=demand&&(b<cursor||b>=cursor+ahead)&&
                                slots[slot]>=cursor&&slots[slot]<cursor+ahead)return;
                        cache.seek((long)slot*BLOCK);
                        cache.write(buf,0,length);
                        slots[slot]=b;
                        notifyAll();
                        if(demand>=0&&!have(demand)&&(demand<first||demand>last))return;
                    }
                }
            }
        }finally{socket=null;c.disconnect();}
    }
    @Override public void close(){
        synchronized(this){
            if(closed)return;
            closed=true;
            Arrays.fill(slots,-1);
            notifyAll();
            try{cache.close();}catch(IOException ignored){}
        }
        worker.interrupt();
        final HttpURLConnection current=socket;
        if(current!=null)new Thread(current::disconnect,"Cancel video range").start();
    }
}
