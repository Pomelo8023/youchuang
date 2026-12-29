import { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'cn.xioyun.youchuang',
  appName: '柚创',
  webDir: '../static-mobile',
  bundledWebRuntime: false,
  server: {
    // 使用 http://localhost 承载前端，与 http://127.0.0.1:8765 同属 HTTP，避免混合内容放行
    androidScheme: 'http',
  },
  android: {
    allowMixedContent: false,
    webContentsDebuggingEnabled: false,
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 2000,
      launchAutoHide: true,
      backgroundColor: '#FAF9F6',
      androidSplashResourceName: 'splash',
      showSpinner: false,
    },
    StatusBar: {
      style: 'light',
      backgroundColor: '#FAF9F6',
    },
  },
};

export default config;