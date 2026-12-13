package local.scenehub.mobile;

import java.io.*;
import java.net.HttpURLConnection;
import java.util.regex.*;

/** Synchronous reads for Android's extractor. No disk, prefetch thread or time-based read-ahead. */
final class DirectPlay implements MediaSource {
    private static final Pattern RANGE=Pattern.compile("bytes ([0-9]+)-([0-9]+)/([0-9]+)");
    private static final int UNIT=128*1024;
    private final ReadAhead.Transport transport;
    private volatile boolean closed;
    private volatile HttpURLConnection active;
    // Keep only the extractor's current network pages. MP4 repeatedly probes
    // its header, index and sample, sometimes just a few bytes apart.
    private final byte[][] pages=new byte[3][UNIT];
    private final long[] offsets={-1,-1,-1};
    private long size=-1;
    private int turn;
    DirectPlay(ReadAhead.Transport transport){this.transport=transport;}
    private int page(long start)throws IOException{
        if(closed)throw new IOException("Stream closed");
        for(int i=0;i<pages.length;i++)if(offsets[i]==start)return i;
        int slot=start==0?0:1+(turn++&1);
        offsets[slot]=-1;
        long last=size<0?start+UNIT-1:Math.min(size-1,start+UNIT-1);
        for(int attempt=0;;attempt++){
            HttpURLConnection c=transport.fetch(start,last);
            active=c;
            try{
                if(closed)throw new IOException("Stream closed");
                c.setReadTimeout(12000);
                if(c.getResponseCode()!=206)throw new IOException("PC did not return a range");
                String header=c.getHeaderField("Content-Range");
                Matcher m=RANGE.matcher(header==null?"":header);
                if(!m.matches())throw new IOException("Missing media range");
                long total=Long.parseLong(m.group(3));
                if(total<=start||(size>=0&&size!=total)||Long.parseLong(m.group(1))!=start||
                        Long.parseLong(m.group(2))!=Math.min(total-1,last))throw new IOException("Unexpected media range");
                size=total;
                try(DataInputStream in=new DataInputStream(c.getInputStream())){
                    in.readFully(pages[slot],0,(int)Math.min(UNIT,size-start));
                }
                if(closed)throw new IOException("Stream closed");
                offsets[slot]=start;
                return slot;
            }catch(IOException e){if(closed||attempt!=0)throw e;}
            finally{active=null;c.disconnect();}
        }
    }
    @Override public synchronized long size() throws IOException{
        if(closed)throw new IOException("Stream closed");
        if(size<0)page(0);
        return size;
    }
    @Override public synchronized int read(long pos,byte[] dst,int off,int length)throws IOException{
        if(closed||pos<0||off<0||length<0||off>dst.length-length)throw new IOException("Invalid read");
        if(length==0)return 0;
        if(pos>=size())return -1;
        int delta=(int)(pos%UNIT);
        int slot=page(pos-delta);
        int n=(int)Math.min(size-pos,Math.min(length,UNIT-delta));
        System.arraycopy(pages[slot],delta,dst,off,n);
        return n;
    }
    @Override public long aheadBytes(){return 0;}
    @Override public void setDuration(long millis){}
    @Override public void close(){
        if(closed)return;
        closed=true;
        HttpURLConnection c=active;
        if(c!=null)new Thread(c::disconnect,"Close direct stream").start();
    }
}
