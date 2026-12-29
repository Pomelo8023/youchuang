package cn.xioyun.youchuang;

import android.Manifest;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.util.Base64;
import android.util.Log;
import android.webkit.JavascriptInterface;

import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import com.getcapacitor.BridgeActivity;

import java.security.SecureRandom;

public class MainActivity extends BridgeActivity {
    private static final String TAG = "YouChuang";
    private static volatile String backendError = "";
    private static volatile boolean backendLaunching = false;
    private static volatile String apiToken = "";

    /**
     * 在标准生命周期内立即创建 Capacitor Bridge（必须在 onCreate 中完成，
     * 否则延迟到 onResume 之后注册 ActivityResult 会抛 IllegalStateException 闪退），
     * Python 后端放到后台线程启动，前端启动屏负责等待 /api/health 就绪。
     */
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        apiToken = generateApiToken();
        BackgroundTaskKeeper.init(getApplicationContext());
        requestNotificationPermissionIfNeeded();
        try {
            if (getBridge() != null && getBridge().getWebView() != null) {
                getBridge().getWebView().addJavascriptInterface(new BootBridge(), "YouChuangNative");
            }
        } catch (Throwable t) {
            Log.w(TAG, "Unable to attach boot bridge", t);
        }
        startPythonBackend();
    }

    private static String generateApiToken() {
        byte[] bytes = new byte[32];
        new SecureRandom().nextBytes(bytes);
        return Base64.encodeToString(bytes, Base64.NO_WRAP | Base64.URL_SAFE);
    }

    private void requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            try {
                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1001);
            } catch (Throwable t) {
                Log.w(TAG, "Request notification permission failed", t);
            }
        }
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
                        .callAttr("start", dataDir, libDir, apiToken)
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

        @JavascriptInterface
        public String getApiToken() {
            return apiToken == null ? "" : apiToken;
        }
    }
}