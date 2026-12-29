package cn.xioyun.youchuang;

import android.content.Context;
import android.content.Intent;
import android.os.Build;

import androidx.core.content.ContextCompat;

/** 供 Python 后端调用的前台保活控制入口。 */
public final class BackgroundTaskKeeper {
    private static Context appContext;
    private static volatile boolean active = false;

    private BackgroundTaskKeeper() {}

    public static synchronized void init(Context context) {
        if (context != null) {
            appContext = context.getApplicationContext();
        }
    }

    public static synchronized void setActive(boolean shouldRun) {
        active = shouldRun;
        Context ctx = appContext;
        if (ctx == null) return;
        Intent intent = new Intent(ctx, TaskKeepAliveService.class);
        try {
            if (shouldRun) {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    ContextCompat.startForegroundService(ctx, intent);
                } else {
                    ctx.startService(intent);
                }
            } else {
                ctx.stopService(intent);
            }
        } catch (Throwable ignored) { }
    }

    public static boolean isActive() {
        return active;
    }
}