# Bohrium Science Space 宿主桥接协议说明 (`BohriumHostBridge v1`)

为了让 **SciFig Studio** 像玻尔科学空间原生功能一样运行（直接读工作空间文件树、与对话 Agent 双向互通、保存工程快照），插件前端内置了标准桥接层 `BohriumHostBridge`。

在真实玻尔宿主环境运行时，桥接层会优先检测 `window.bohrium`（注入 SDK）或 `window.parent.postMessage`（iframe 宿主通道）；在本地离线浏览器打开时，自动降级为「模拟工作区文件树 + 剪贴板兜底」，保证研发联调与演示 100% 可用。

## 1. 插件 → 玻尔宿主（出站事件）

| 事件类型 (`type`) | 用途 | Payload 示例 |
| :--- | :--- | :--- |
| `bohrium:workspace:list_files` | 拉取当前工作空间内的 `.csv / .xlsx / .png / .svg / .scifig.json` | `{ extensions: [".csv",".png",".svg",".scifig.json"] }` |
| `bohrium:workspace:read_file` | 读取工作空间指定文件（CSV 文本或图片 DataURL） | `{ path: "experiments/growth_curve.csv" }` |
| `bohrium:workspace:save_file` | 将导出整图（PNG/SVG）或工程文件 `.scifig.json` 直接写入工作空间 | `{ path: "figures/Fig1_Nature.svg", content: "...", mime: "image/svg+xml" }` |
| `bohrium:agent:followup` | 在画布选中某子图（如 Fig 1b）后，发回对话区让 Agent 写 Results 或查审稿漏洞 | `{ plugin: "scifig-studio", panelLabel: "b", action: "write_results", prompt: "...", statsJson: {...} }` |

## 2. 玻尔宿主 / Agent → 插件（入站事件）

玻尔对话 Agent 执行完数据处理或用户说出“把这几张图拼成 Nature 双栏图”时，可通过 `iframe.contentWindow.postMessage(...)` 直接驱动插件画布：

| 事件类型 (`type`) | 效果 | Payload 示例 |
| :--- | :--- | :--- |
| `bohrium:scifig:load_panels` | 将工作区多张图片/图表直接灌入「多图拼版」并自动切到拼版页 | `{ layout: "grid2x2", journal: "nature_double", panels: [{ title: "...", src: "..." }] }` |
| `bohrium:scifig:load_data` | 将对话区算好的表格数据直接载入「数据图」画布 | `{ chartType: "line", title: "...", data: {...} }` |
| `bohrium:theme:change` | 实时同步玻尔科学空间明暗主题 | `{ theme: "dark" \| "light" }` |

## 3. 工程文件与版本管理规范 (`.scifig.json`)

每次保存快照生成纯文本 JSON，可直接存入工作空间并用 Git/玻尔版本历史追踪：
```json
{
  "schema": "scifig-project-v1",
  "savedAt": "2026-12-22T06:30:00Z",
  "versionLabel": "v2 - Nature 双栏配色版",
  "composer": { "journal": "nature_double", "layout": "top1bottom2", "labelStyle": "lower_bold", "panels": [] }
}
```
