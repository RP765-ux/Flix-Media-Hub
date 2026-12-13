package local.scenehub.mobile;

import java.io.Closeable;
import java.io.IOException;

/** One stream belongs to one native playback session. */
interface MediaSource extends Closeable {
    long size() throws IOException;
    int read(long pos,byte[] dst,int off,int length) throws IOException;
    long aheadBytes();
    void setDuration(long millis);
    void close();
}
