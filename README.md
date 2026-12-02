# Coda CarPlay IPA

基于 [Wow-CaiCai/Coda](https://github.com/Wow-CaiCai/Coda) 官方未签名 IPA 的 CarPlay 启用补丁，面向 iOS 16.0+ / TrollStore。

## 原理

上游源码里 CarPlay 功能（推荐 / 精选 / 漫游 / 我的 四个标签、播放队列、Now Playing 按钮）已经完整编译进二进制，但 Release 构建刻意关掉了三样东西：

| 项 | 官方 Release | 本补丁 |
|---|---|---|
| `UISupportsCarPlay` | 无 | `true` |
| `UIApplicationSceneManifest` → `CPTemplateApplicationSceneSessionRoleApplication` | 无 | `CodaIOS.CarPlaySceneDelegate` |
| `com.apple.developer.carplay-audio` entitlement | 无 | 用 `ldid -S` 嵌入 |

TrollStore 安装时会从原二进制的签名里读出 entitlements 并用伪证书重签，因此这一步是必须的；普通 AltStore/SideStore 侧载拿不到该权限。

本补丁不修改 Coda 源码，只改 IPA 的 Info.plist 与签名。Bundle ID 改为 `wow.caicai.coda.carplay`，可与官方版共存（登录数据需重新导入）。

## 使用

1. 从本仓库 Releases 下载 `Coda-CarPlay-<版本>.ipa`。
2. 用 TrollStore 打开 IPA → Install。
3. 首次启动后，用网易云账号扫码登录（CarPlay 的「我的 / 漫游」依赖登录态）。
4. 连接 CarPlay（车机或 Xcode CarPlay 模拟器）→ 车机主屏应出现 **Coda CarPlay** 图标。

## 排障

- 车机里看不到图标：确认 TrollStore 里该 App 的 entitlements 含 `com.apple.developer.carplay-audio`；不同车机对音频类 App 的展示策略不同，部分车机需要 CarPlay 设置里手动开启/允许。
- 能看到图标但内容空白：先确认手机端已登录网易云、网络可用；CarPlay 页面数据来自同一套 API。
- 安装报 171（同 Bundle ID 冲突）：本包用独立 Bundle ID，正常不会冲突；如手动改过 ID，用 TrollStore 的 Force Installation。
- 安装报 173：TrollStore 设置里安装 ldid 后重试。

## 重新构建

Actions → `Build Coda CarPlay IPA` → Run workflow，选择上游 tag。产物同时上传为 artifact 与 release。
