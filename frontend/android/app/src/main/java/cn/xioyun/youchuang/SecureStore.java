package cn.xioyun.youchuang;

import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * Android Keystore 本地敏感配置加密工具。
 * - encrypt/decrypt：使用 Android Keystore 中不可导出的 AES-GCM 密钥保护 config.json。
 * - encryptWithPassword/decryptWithPassword：用于密钥备份导入导出（PBKDF2 + AES-GCM）。
 */
public final class SecureStore {
    private static final String ANDROID_KEYSTORE = "AndroidKeyStore";
    private static final String CONFIG_KEY_ALIAS = "youchuang_config_key_v1";
    private static final String AES_GCM = "AES/GCM/NoPadding";
    private static final int GCM_TAG_BITS = 128;
    private static final int BACKUP_VERSION = 1;
    private static final int PBKDF2_ITERATIONS = 120000;

    private SecureStore() {}

    private static synchronized SecretKey getOrCreateConfigKey() throws Exception {
        KeyStore keyStore = KeyStore.getInstance(ANDROID_KEYSTORE);
        keyStore.load(null);
        if (keyStore.containsAlias(CONFIG_KEY_ALIAS)) {
            KeyStore.Entry entry = keyStore.getEntry(CONFIG_KEY_ALIAS, null);
            if (entry instanceof KeyStore.SecretKeyEntry) {
                return ((KeyStore.SecretKeyEntry) entry).getSecretKey();
            }
        }
        KeyGenerator keyGenerator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, ANDROID_KEYSTORE);
        KeyGenParameterSpec spec = new KeyGenParameterSpec.Builder(
                CONFIG_KEY_ALIAS,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .setRandomizedEncryptionRequired(true)
                .setUserAuthenticationRequired(false)
                .build();
        keyGenerator.init(spec);
        return keyGenerator.generateKey();
    }

    public static String encrypt(String plaintext) throws Exception {
        Cipher cipher = Cipher.getInstance(AES_GCM);
        cipher.init(Cipher.ENCRYPT_MODE, getOrCreateConfigKey());
        byte[] iv = cipher.getIV();
        byte[] ciphertext = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));
        ByteBuffer out = ByteBuffer.allocate(1 + iv.length + ciphertext.length);
        out.put((byte) BACKUP_VERSION);
        out.put(iv);
        out.put(ciphertext);
        return Base64.encodeToString(out.array(), Base64.NO_WRAP);
    }

    public static String decrypt(String encoded) throws Exception {
        byte[] data = Base64.decode(encoded, Base64.DEFAULT);
        if (data.length < 1 + 12 + 16 || data[0] != BACKUP_VERSION) {
            throw new SecurityException("配置密文格式无效");
        }
        ByteBuffer buf = ByteBuffer.wrap(data);
        buf.get(); // version
        byte[] iv = new byte[12];
        buf.get(iv);
        byte[] ciphertext = new byte[buf.remaining()];
        buf.get(ciphertext);
        Cipher cipher = Cipher.getInstance(AES_GCM);
        cipher.init(Cipher.DECRYPT_MODE, getOrCreateConfigKey(), new GCMParameterSpec(GCM_TAG_BITS, iv));
        return new String(cipher.doFinal(ciphertext), StandardCharsets.UTF_8);
    }

    private static SecretKey deriveBackupKey(char[] password, byte[] salt) throws Exception {
        PBEKeySpec spec = new PBEKeySpec(password, salt, PBKDF2_ITERATIONS, 256);
        try {
            SecretKeyFactory factory = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            byte[] keyBytes = factory.generateSecret(spec).getEncoded();
            return new SecretKeySpec(keyBytes, "AES");
        } finally {
            spec.clearPassword();
        }
    }

    public static String encryptWithPassword(String plaintext, String password) throws Exception {
        byte[] salt = new byte[16];
        byte[] iv = new byte[12];
        SecureRandom random = new SecureRandom();
        random.nextBytes(salt);
        random.nextBytes(iv);
        Cipher cipher = Cipher.getInstance(AES_GCM);
        cipher.init(Cipher.ENCRYPT_MODE, deriveBackupKey(password.toCharArray(), salt), new GCMParameterSpec(GCM_TAG_BITS, iv));
        byte[] ciphertext = cipher.doFinal(plaintext.getBytes(StandardCharsets.UTF_8));
        ByteBuffer out = ByteBuffer.allocate(1 + salt.length + iv.length + ciphertext.length);
        out.put((byte) BACKUP_VERSION);
        out.put(salt);
        out.put(iv);
        out.put(ciphertext);
        return Base64.encodeToString(out.array(), Base64.NO_WRAP);
    }

    public static String decryptWithPassword(String encoded, String password) throws Exception {
        byte[] data = Base64.decode(encoded.trim(), Base64.DEFAULT);
        if (data.length < 1 + 16 + 12 + 16 || data[0] != BACKUP_VERSION) {
            throw new SecurityException("备份格式无效或版本不兼容");
        }
        ByteBuffer buf = ByteBuffer.wrap(data);
        buf.get(); // version
        byte[] salt = new byte[16];
        byte[] iv = new byte[12];
        buf.get(salt);
        buf.get(iv);
        byte[] ciphertext = new byte[buf.remaining()];
        buf.get(ciphertext);
        try {
            Cipher cipher = Cipher.getInstance(AES_GCM);
            cipher.init(Cipher.DECRYPT_MODE, deriveBackupKey(password.toCharArray(), salt), new GCMParameterSpec(GCM_TAG_BITS, iv));
            return new String(cipher.doFinal(ciphertext), StandardCharsets.UTF_8);
        } catch (javax.crypto.AEADBadTagException e) {
            throw new SecurityException("备份密码错误或文件已损坏");
        }
    }
}