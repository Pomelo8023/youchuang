# 圆体字体放置说明

## 为什么需要本地字体？

你的应用是安卓APK，不同品牌手机（小米/华为/OPPO/vivo）系统字体不同，
只有打包本地字体才能确保所有设备显示统一的圆体效果。

## 操作步骤

### 1. 下载字体

推荐「寒蝉全圆体」（免费可商用）：
- 下载地址：https://github.com/ChillFish8/ChillRoundF/releases
- 或搜索「寒蝉全圆体」从字体网站下载
- 也可以用其他圆体（站酷快乐体、思源圆角等）

### 2. 重命名

将下载的字体文件重命名为：`ChillRoundF.ttf`

### 3. 放置位置

把 `ChillRoundF.ttf` 放到以下目录：

```
frontend/public/fonts/ChillRoundF.ttf
```

放置后目录结构：
```
frontend/
└── public/
    └── fonts/
        └── ChillRoundF.ttf
```

### 4. 重新构建

```bash
cd frontend
npm run build
```

构建后字体会自动复制到 `static/fonts/` 目录。

### 5. 打包APK

重新打包APK时，确保 `static/fonts/` 目录被包含进去。

## 减小APK体积（可选）

中文字体文件通常 5-15MB，会增加APK体积。
建议使用字体子集化工具，只保留常用3500汉字：

- 在线工具：https://www.fontke.com/tool/subfont/
- 或使用 font-spider、字蛛等工具
- 子集化后字体可压缩到 2-3MB

## 字体加载失败会怎样？

如果字体文件没放对位置，会自动回退到系统字体：
- iPhone：Yuanti SC（系统圆体）
- 安卓：系统默认字体

不会影响功能，只是字体不统一。
