# Greenhouse / Lever 候选人侧 Autofill 预览：真实可行性验证

**结论一句话：** Lever 的「上传简历 → 当场解析回填 → 不点 Submit」方案**成立**；Greenhouse 现在**不成立**（上传只当附件，回填走 MyGreenhouse/SEEK 档案，不是简历解析预览）。你关于「单次自测三堵墙 / 需要基线」的论证**成立**，且被本次对照实验直接打出来。

测试时间：2026-07-13。全部请求打的是生产环境公开候选人页，未点 Submit，未创建申请。

---

## 1. 原方案三个承诺 vs 实测

| 承诺 | Lever | Greenhouse（现行 job-boards） |
|---|---|---|
| 不用买账号 | ✅ 公开 apply 页即可 | ❌ Quick Apply 要 MyGreenhouse；简历上传本身也不解析 |
| 不用真投递 | ✅ 上传触发 `POST /parseResume`，UI 显示 Analyzing → Success，可不点 Submit | ✅ 上传只到 S3 附件，字段仍空；但不产生「解析预览」 |
| 是真实系统解析引擎 | ✅ 生产 `jobs.lever.co/parseResume` | ❌ 前端无 `parseResume`；回填来自档案 autofiller |

### Lever（成立）

- 入口：`https://jobs.lever.co/<company>/<posting>/apply`
- 前端：`/js/parseResume.js`，文案含 `Analyzing resume...` / `Success!` / `Couldn't auto-read resume.`
- 请求：`POST /parseResume`，`FormData(resume, accountId)`
- 浏览器实测（Palantir）：上传 `A_clean_single_col.pdf` 后字段被填：

```
name=Alex Rivera
email=alex.rivera.test@example.com
phone=4155550198
location=San Francisco, CA, USA
org=Northwind Labs
linkedin=https://www.linkedin.com/in/alexriveratest
github=https://github.com/alexrive   # PDF 截断噪声
```

截图：`results/lever_palantir_after_upload.png`

### Greenhouse（不成立为「简历解析预览」）

- 入口：`https://job-boards.greenhouse.io/<company>/jobs/<id>`
- 浏览器实测（Discord）：上传同一 PDF 后 `first_name/last_name/email/phone/school` **全部仍空**
- 网络只有：
  - `boards.greenhouse.io/uncacheable_attributes/presigned_fields?...resume...`
  - `POST grnhse-prod-jben-*.s3.amazonaws.com/`（附件上传）
- 前端 JS 明确是 MyGreenhouse / SEEK **档案** autofill：`educationAutofiller` / `employmentAutoFiller`，**没有** resume parse 路径

截图：`results/greenhouse_discord_after_upload.png`

补充：许多常被举例的公司（Stripe/Airbnb/Dropbox 等）已不再落在经典 `boards.greenhouse.io/<token>`；Lever 上大量科技公司 board 也已 404。可行入口仍在，但「随便点 Stripe」不再是稳操作。

---

## 2. Lever 实际回填范围（比宣传窄）

`parseResume` 返回字段只有：

`name, email, phone, position, location, links[], resumeStorageId`

前端也只写这些 input。

**不会**自动填：

- 完整工作经历条目（多段 title/date/bullet）
- 教育背景结构化字段（学校/学位/年份）
- 公司自定义 cards / screening questions

所以原文「姓名、联系方式、工作经历、教育背景等」对 Lever **说大了**：能稳测的是联系信息 + 当前公司 + 社交链接 + 地点结构化质量。

注意：会返回 `resumeStorageId`，说明文件进了 Lever 临时存储；但没有 Submit 就不会变成正式申请。

---

## 3. 「三堵墙 / 基线」是否成立？

### 墙 1：没有基线，读不懂好坏 —— **成立**

同内容、不同写法，Lever 结果差异很大：

| 变体 | position | location 细节 | GitHub |
|---|---|---|---|
| A 单栏干净 TXT | Northwind Labs ✅ | SF/CA/94105 ✅ | 完整 ✅ |
| A 同内容 PDF | Northwind Labs ✅ | SF/CA/94105 ✅ | **截断** `.../alexrive` |
| C education-first | Northwind Labs ✅ | **Bay Area**（无 city/region/zip） | 无 |
| D 图标双栏 TXT | **空** | SF/CA（无 zip） | 有 |
| D 图标双栏 PDF | **Contoso Systems（错！应是 Northwind）** | SF/CA（无 zip） | 有 |

用户只测一次看到 City/Company 空或错，无法判断是「引擎常态噪声」还是「版式致命伤」。这正是基线库的价值。

### 墙 2：单点样本被公司配置污染 —— **成立，但要分层**

- **引擎层（Lever `/parseResume`）**：同一简历在 Palantir 与 Spotify 结果几乎一致 → 解析引擎是共享的，不是每家公司各搞一套。
- **页面层（用户肉眼看到的表单）**：配置差异真实存在  
  - Greenhouse：Discord 有 `candidate_location` + Education UI；Vercel 无 location 字段；Anthropic 自定义题完全不同。  
  - Lever：Palantir/Spotify 核心字段相同，但 Spotify 多了 `Other website`、`What is your location?` 等；自定义 cards 各家不同。

所以：若用户用「这个职位页填没填上」当结论，会被公司模板污染；若要谈引擎行为，需要跨公司交叉，或直接读解析 API 输出。

### 墙 3：没有对照组无法归因 —— **成立，且本次已归因**

控制变量结果：

- 干净单栏 → `position=Northwind Labs`
- 仅改成图标/双栏 TXT → `position=""`
- 同内容图标 PDF → `position=Contoso Systems`（抽到旧公司）

没有 A/B/C/D 变体库，用户无法把失败归因到「图标/双栏」而不是「Lever 本身不行」或「这份人写得差」。

**一句话验证你的概括：** 单次自测只给数据点；基线 + 跨入口 + 对照组才给「这个数据点在统计/因果上说明什么」。本次实验本身就是后者的最小复现。

---

## 4. 对产品叙事的修正建议

1. **不要再把 Greenhouse 和 Lever 绑成同一套「上传即解析预览」。**  
   - Lever：候选人侧 resume parse preview ✅  
   - Greenhouse：MyGreenhouse/SEEK profile autofill；resume upload ≠ parse preview ❌
2. **Lever 可测字段要写准：** name / email / phone / location / current company / social links；不要承诺完整 education/experience 结构化回填。
3. **「一天跑完第一轮」对 Lever API 路径非常可行**（本报告已用脚本打通）；对「肉眼截图 Greenhouse」路径测不到解析质量。
4. **三堵墙论证可保留**，并用本仓库 `results/` 作为最小证据包。

---

## 5. 复现

```bash
# Lever 生产解析（不提交申请）
python3 scripts/run_lever_parse.py

# 浏览器对照（需 playwright chromium）
python3 scripts/browser_smoke.py
```

产物：

- `resumes/` 4 个内容等价变体（TXT+PDF）
- `results/*.json` 解析响应
- `results/*_browser_test.json` + 截图
- `results/summary_table.json`
