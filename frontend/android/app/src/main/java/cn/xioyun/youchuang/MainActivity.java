package cn.xioyun.youchuang;

import android.util.Log;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import com.getcapacitor.BridgeActivity;

import java.net.InetSocketAddress;
import java.net.Socket;

public class MainActivity extends BridgeActivity {
    private static final String TAG = "YouChuang";
    private static final int SERVER_PORT = 8765;

    private void startPythonBackend() {
        try {
            if (!Python.isStarted()) {
                Python.start(new AndroidPlatform(this));
            }
            String dataDir = getFilesDir().getAbsolutePath();
            String libDir = getApplicationInfo().nativeLibraryDir;
            Object result = Python.getInstance()
                    .getModule("youchuang_mobile")
                    .callAttr("start", dataDir, libDir)
                    .toJava(Object.class);
            Log.i(TAG, "Python backend start result: " + result);
        } catch (Throwable t) {
            Log.e(TAG, "Python backend start failed", t);
        }
    }

    private void loadWebView() {
        super.load();
    }

    @Override
    public void load() {
        new Thread(() -> {
            startPythonBackend();
            boolean ready = false;
            for (int i = 0; i < 150; i++) {
                try (Socket socket = new Socket()) {
                    socket.connect(new InetSocketAddress("127.0.0.1", SERVER_PORT), 300);
                    ready = true;
                    break;
                } catch (Exception ignored) {
                    try {
                        Thread.sleep(200);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        break;
                    }
                }
            }
            Log.i(TAG, "Local backend ready=" + ready);
            runOnUiThread(this::loadWebView);
        }, "yc-wait-backend").start();
    }
}
