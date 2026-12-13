package local.scenehub.mobile;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Optional PC identity and pairing code. Account credentials are never stored. */
final class Pairing {
    private static final String KEY="local.scenehub.mobile.pairing";
    private static final String STORE="AndroidKeyStore";
    final String address,pin,code;
    Pairing(String address,String pin,String code){this.address=address;this.pin=pin;this.code=code;}
    private static SecretKey key(boolean create)throws Exception{
        KeyStore store=KeyStore.getInstance(STORE);
        store.load(null);
        SecretKey key=(SecretKey)store.getKey(KEY,null);
        if(key!=null||!create)return key;
        KeyGenerator generator=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,STORE);
        generator.init(new KeyGenParameterSpec.Builder(KEY,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256).build());
        return generator.generateKey();
    }
    boolean save(Context c){
        try{
            Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
            aes.init(Cipher.ENCRYPT_MODE,key(true));
            byte[] data=aes.doFinal((address+"\n"+pin+"\n"+code).getBytes(StandardCharsets.UTF_8));
            return c.getSharedPreferences(KEY,0).edit().putString("iv",Base64.encodeToString(aes.getIV(),Base64.NO_WRAP))
                .putString("data",Base64.encodeToString(data,Base64.NO_WRAP)).commit();
        }catch(Exception e){return false;}
    }
    static Pairing load(Context c){
        android.content.SharedPreferences prefs=c.getSharedPreferences(KEY,0);
        if(!prefs.contains("data"))return null;
        try{
            Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
            byte[] iv=Base64.decode(prefs.getString("iv",""),Base64.NO_WRAP);
            aes.init(Cipher.DECRYPT_MODE,key(false),new GCMParameterSpec(128,iv));
            String[] parts=new String(aes.doFinal(Base64.decode(prefs.getString("data",""),Base64.NO_WRAP)),
                StandardCharsets.UTF_8).split("\n");
            if(parts.length==3&&Connection.valid(parts[0])&&parts[1].matches("[a-f0-9]{16}|[a-f0-9]{64}")
                    &&parts[2].matches("[a-f0-9]{8}"))return new Pairing(parts[0],parts[1],parts[2]);
        }catch(Exception ignored){}
        forget(c);
        return null;
    }
    static void forget(Context c){
        c.getSharedPreferences(KEY,0).edit().clear().apply();
        try{
            KeyStore store=KeyStore.getInstance(STORE);
            store.load(null);
            store.deleteEntry(KEY);
        }catch(Exception ignored){}
    }
}
