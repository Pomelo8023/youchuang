# Add project specific ProGuard rules here.
# You can control the set of applied configuration files using the
# proguardFiles setting in build.gradle.
#
# For more details, see
#   http://developer.android.com/guide/developing/tools/proguard.html

# If your project uses WebView with JS, uncomment the following
# and specify the fully qualified class name to the JavaScript interface
# class:
#-keepclassmembers class fqcn.of.javascript.interface.for.webview {
#   public *;
#}

# Uncomment this to preserve the line number information for
# debugging stack traces.
#-keepattributes SourceFile,LineNumberTable

# If you keep the line number information, uncomment this to
# hide the original source file name.
#-renamesourcefileattribute SourceFile


# Chaquopy / Python 反射访问
-keep class com.chaquo.** { *; }
-keep class cn.xioyun.youchuang.** { *; }
-keepclassmembers class cn.xioyun.youchuang.** { *; }
# Capacitor / Cordova 插件反射
-keep class com.getcapacitor.** { *; }
-keepclassmembers class com.getcapacitor.** { *; }
-keep class com.getcapacitor.plugin.** { *; }
-keep class org.apache.cordova.** { *; }
# AndroidX WebKit / 安全加密
-keep class androidx.security.** { *; }
-keep class android.security.** { *; }
-dontwarn org.conscrypt.**
