package cn.xioyun.youchuang;

import android.os.Bundle;
import android.util.Log;
import android.webkit.JavascriptInterface;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    private static final String TAG = "YouChuang";
    private static volatile String backendError = "";
    private static volatile boolean backendLaunching = false;

    /**
     * 在标准生命周期内立即创建 Capacitor Bridge（必须在 onCreate 中完成，
     * 否则延迟到 onResume 之后注册 ActivityResult 会抛 IllegalStateException 闪退），
     * Python 后端放到后台线程启动，前端启动屏负责等待 /api/health 就绪。
     */
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            if (getBridge() != null && getBridge().getWebView() != null) {
                getBridge().getWebView().addJavascriptInterface(new BootBridge(), "YouChuangNative");
            }
        } catch (Throwable t) {
            Log.w(TAG, "Unable to attach boot bridge", t);
        }
        startPythonBackend();
    }

    private void startPythonBackend() {
        if (backendLaunching) {
            return;
        }
        backendLaunching = true;
        try {
            // Chaquopy 初始化在主线程按官方示例执行，耗时很短的 native 装载；
            // 真正耗时的 server import 和 uvicorn 启动都在下面的后台线程中。
            if (!Python.isStarted()) {
                Python.start(new AndroidPlatform(getApplicationContext()));
            }
        } catch (Throwable t) {
            backendLaunching = false;
            backendError = "Python 初始化失败: " + t;
            Log.e(TAG, "Python.start failed", t);
            return;
        }

        new Thread(() -> {
            try {
                String dataDir = getFilesDir().getAbsolutePath();
                String libDir = getApplicationInfo().nativeLibraryDir;
                Object result = Python.getInstance()
                        .getModule("youchuang_mobile")
                        .callAttr("start", dataDir, libDir)
                        .toJava(Object.class);
                Log.i(TAG, "Python backend start result: " + result);
            } catch (Throwable t) {
                backendError = "内置服务启动失败: " + t;
                Log.e(TAG, "Python backend start failed", t);
            }
        }, "yc-backend-start").start();
    }

    public static class BootBridge {
        @JavascriptInterface
        public String getBackendError() {
            String err = backendError;
            return err == null ? "" : err;
        }
    }
}
