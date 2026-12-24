# Sony S-Log3 to Rec.2100 PQ (HDR10) Technical 3D LUTs

[English](README_EN.md) | **简体中文**

一套严格按 **ITU-R BT.2100 / BT.2408** 与 **索尼官方 S-Log3 规格** 数学推导、可完全复现的 **Sony S-Log3 → Rec.2100 PQ (ST 2084 / BT.2020)** 纯净技术还原 3D LUT（`.cube`）及 Python 生成/校验工具。

> **重要说明（行业最佳实践）**：如果你的剪辑/调色软件支持原生宽色域浮点色彩管理（如 **DaVinci Resolve RCM / CST**、**Premiere Pro 25.2+**、**Final Cut Pro**），**强烈建议优先使用软件内置的 32-bit 浮点解析转换**，而不是 3D LUT。
>
> 本仓库主要服务于以下场景：
> - **Premiere Pro 2022–2024（v22–v24）**（原生不支持 S-Log3 自动转 Rec.2100 PQ）
> - **剪映专业版 / 必剪 / OBS / FFmpeg (`lut3d`)** 等不支持完整索尼 Log→PQ 色彩管理的工具
> - **HDR 监看器 / 外录机**（Atomos、SmallHD、Portkeys 等，提供专用 `33×33×33` 版本）

---

## 核心特性

- **精确匹配索尼官方 S-Log3 Full Range (0–1023) 曲线**：0% 黑电平 = `95/1023`，18% 中灰 = `420/1023`。
- **双色域独立校准**：同时提供 **S-Gamut3（索尼 PP9）** 与 **S-Gamut3.Cine（索尼 PP8，多数微单默认）**，严格 D65 矩阵转换至 `ITU-R BT.2020`。
- **ACES 风格 C1 平滑色域压缩**：内圈约 90% 的 BT.2020 色域（含全部自然色、肤色、Rec.709）**零改动**，仅对超出 BT.2020 边界的极端 S-Gamut3 高饱和灯光平滑压回，**0 处负通道硬裁切**。
- **ITU-R BT.2100 / BT.2408 亮度型 OOTF（γ = 1.20）**：`100% 漫反射白 = 203 nits`，`18% 中灰 = 25.9 nits`，避免逐通道幂运算导致的饱和度畸变。
- **全空间 C1 平滑高光滚降 + 保色相自然泛白（Path-to-White）**：
  - 同时对亮度 `Y` 和通道峰值 `max(RGB)` 施加有理函数滚降，再闭式求解混合权重，在保证输出亮度 `Y_out = rolloff(Y)` 且线性色相完全不变的前提下，实现高饱和灯光自然过渡到高光白芯，**消除硬阈值拐点、色带与通道反转**。
- **全套脚本开源可复现**：附带 `generate_luts.py`（支持自定义峰值/膝点/尺寸）与 `verify_luts.py`（自动化全网格数学回读校验）。

---

## 文件清单与选用指南

### 1. 常规剪辑 / 调色（推荐 `65×65×65`）

| 文件路径 | 相机色域 | 峰值亮度 | 高光膝点 | 推荐用途 |
|---|---|---|---|---|
| [`luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65.cube`](luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65.cube) | **S-Gamut3** (PP9) | **1000 nits** | 350 nits | **首选**：B 站 / YouTube / 手机 / 主流 HDR 电视 |
| [`luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65.cube`](luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65.cube) | **S-Gamut3.Cine** (PP8) | **1000 nits** | 350 nits | **首选**（多数 A7S3/FX3/A7M4/ZV-E1 用户） |
| [`luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_65.cube`](luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_65.cube) | **S-Gamut3** (PP9) | 2000 nits | 700 nits | 高峰值 HDR 监看器 / 2000 nits 母版 |
| [`luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_65.cube`](luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_65.cube) | **S-Gamut3.Cine** (PP8) | 2000 nits | 700 nits | 高峰值 HDR 监看器 / 2000 nits 母版 |

### 2. 机内 / 外录机 / HDR 监看器（`33×33×33`）

Atomos、SmallHD 等硬件监看器通常仅支持 `33³` 尺寸且要求 LF 换行，以下文件已专门处理：
- [`luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_33.cube`](luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_33.cube)
- [`luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_33.cube`](luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_33.cube)
- [`luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_33.cube`](luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_33.cube)
- [`luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_33.cube`](luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_33.cube)

### 3. Premiere Pro 22–24 覆盖 Rec.2100 PQ 专用补偿版（请先阅读说明）

- [`luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube`](luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube)
- [`luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube`](luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube)

详见 [`luts/premiere_v22_v24_override_fix/README.md`](luts/premiere_v22_v24_override_fix/README.md)。**切勿在达芬奇、Pr 25.2+、剪映或 FFmpeg 中使用此目录下的文件！**

---

## 正确使用方式

### 1. 通用铁律：把转换 LUT 放在调色链的**最后一步**
- **不要**把 LUT 放在素材的「基本校正 → 输入 LUT」然后再调曝光/高光——那样你在滑块里调的是已经被压缩和 PQ 编码后的画面，会丢失 S-Log3 的高光找回能力。
- **正确做法**：先在素材本身（S-Log3 空间）调曝光、白平衡、高光找回，最后用**顶层调整图层**（或最后一个调色节点）统一挂载本转换 LUT。

### 2. Premiere Pro 2022–2024（v22–v24）流程
1. **序列设置**：
   - `工作色彩空间`：`Rec. 2100 PQ`
   - `图形白色`：`203 nits`
   - 勾选 **`最大位深度`**（非常重要，防止 8-bit 断层）
   - 项目设置确认 `LUT 插值方法 = 四面体`
2. **素材设置**（项目面板全选索尼素材 → 右键「修改 → 解释素材」）：
   - `色彩空间覆盖` 选 **`Rec. 2100 PQ`**（使原始 S-Log3 信号 1:1 透传进入 PQ 序列）。
   - *关于是否选用 `Pr22OverrideFix` 版*：详见 [`luts/premiere_v22_v24_override_fix/README.md`](luts/premiere_v22_v24_override_fix/README.md) 的 10 秒示波器判别法。
3. **调色与挂 LUT**：
   - 顶层新建**调整图层**挂载对应色域的 `1000nits_65.cube`。
   - 逐镜头的曝光/白平衡/高光调整在下方素材自身的 Lumetri 中完成。
4. **导出 HDR10 (PQ)**：
   - 格式：**HEVC (H.265)**，配置文件 **`Main10`（10-bit）**
   - 勾选：**以最大深度渲染**、**Rec. 2020 色彩原色**、**高动态范围 (PQ)**、**包含 HDR10 元数据**
   - 元数据推荐：主控显示最大 `1000 nits` / 最小 `0.0001 nits`，`MaxCLL = 1000`，`MaxFALL = 200~400`
   - 若硬件编码导出后播放器未识别 HDR，请改用**软件编码**。

### 3. FFmpeg 命令行转换示例（10-bit HEVC HDR10）
```bash
ffmpeg -i input_slog3.mp4 \
  -vf "lut3d=file='luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65.cube':interp=tetrahedral" \
  -c:v libx265 -pix_fmt yuv420p10le -crf 18 \
  -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc \
  -x265-params "hdr-opt=1:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:master-display=G(8500,39850)B(6550,2300)R(35400,14600)WP(15635,16450)L(10000000,1):max-cll=1000,300" \
  -c:a copy output_pq_hdr10.mp4
```

---

## 数学管线与已知局限

### 转换管线
1. **S-Log3 EOTF（Full Range 0–1023）** → 场景线性反射率
2. **主色矩阵（D65）**：`S-Gamut3` 或 `S-Gamut3.Cine` → 线性 `BT.2020`
3. **色域压缩（ACES RGC 风格）**：在 `d = (max - c)/max` 距离空间内对 `d > thresh`（`S-Gamut3`: `[0.92, 0.88, 0.94]`；`S-Gamut3.Cine`: `[0.90, 0.86, 0.92]`，`p = 1.5`）平滑映射到 `[thresh, 1.0)`，保证 `RGB ≥ 0`
4. **BT.2100 / BT.2408 亮度型 OOTF**：`RGB_nits = 203.0 × Y^0.2 × RGB`
5. **精确亮度 & 保色相 C1 高光滚降**：
   - `Y_out = rolloff(Y)`、`M_out = rolloff(max(RGB))`（有理膝点 `knee + s·u/(u+s)`）
   - `RGB_base = RGB_nits × (M_out / M)`，`t = (Y_out - Y_base) / (M_out - Y_base) ∈ [0, 1]`
   - `RGB_final = (1 - t)·RGB_base + t·M_out`
6. **SMPTE ST 2084 (PQ) OETF** → `[0.0, 1.0]`

### 已知物理局限（纯 3D `.cube` 固有特性）
- 为兼容所有软件（特别是 Premiere Pro 与外录机），`.cube` 使用标准 `DOMAIN_MIN 0.0 0.0 0.0`。由于 S-Log3 的 0% 黑电平在 `95/1023` 而 PQ 在 `0~0.15 nits` 极陡峭，65³ 网格在极暗部（10-bit 码值 `95–108`）存在约 `-10 / +13.8` 个 10-bit 码值的固有四面体插值误差。
- 如果在全黑环境的 OLED 屏幕上觉得纯黑极轻微发灰，可在最后一步微压一点黑位；对极暗部精度有极致要求的商业项目，请直接使用达芬奇 / Pr 25.2+ 原生色彩管理。

---

## 自定义生成与自动化校验

```bash
pip install -r requirements.txt

# 重新生成全部 10 个标准 LUT
python generate_luts.py

# 对全部生成的 .cube 执行回读与数学校验
python verify_luts.py

# 自定义参数生成单个 LUT（例如：S-Gamut3.Cine，峰值 1500 nits，膝点 500 nits，65^3）
python generate_luts.py --custom --gamut SGamut3Cine --size 65 --peak 1500 --knee 500
```

## License

[MIT License](LICENSE) — 可自由用于个人及商业视频项目、修改与再分发。
