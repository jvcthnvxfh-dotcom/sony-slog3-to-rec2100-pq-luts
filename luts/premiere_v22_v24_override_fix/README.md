# Premiere Pro 22–24 `Color Space Override → Rec.2100 PQ` Dedicated LUTs

> **WARNING / 警告**：本目录中的 LUT 仅用于 **Premiere Pro 2022–2024 (v22–v24)** 且同时满足以下条件的工作流：
> 1. 索尼相机录制 S-Log3 MP4（内部 `CodingEquations = rec709`，H.264/H.265 VUI 矩阵标记为未指定 `2`）。
> 2. 在 Premiere Pro「解释素材 → 色彩空间覆盖」中将素材强制设为 **`Rec. 2100 PQ` (`9,16,9,Full,YCC`)**。
>
> **不要**在 DaVinci Resolve、Premiere Pro 25.2+、Final Cut Pro、剪映、FFmpeg 或外录机中使用本目录 LUT，否则会导致彩色偏移！请使用上级目录的 `luts/65x65x65/` 或 `luts/33x33x33/` 标准版。

## 原理说明 / Why This Exists

Sony XAVC S-Log3 MP4 files encode YCbCr using the **Rec.709 matrix** (`CodingEquations = rec709`), while their H.264/HEVC VUI flags are typically unspecified (`2/2/2`). When overriding the media color space in Premiere Pro 22–24 to **Rec.2100 PQ (`9,16,9,Full,YCC`)** to force a 1:1 passthrough into a PQ timeline, Premiere may decode the YCbCr stream using the **BT.2020 YCbCr matrix (`9`)** instead of Rec.709 (`1`).

This shifts saturated colors before the LUT ever sees them (neutral grays remain unchanged, while saturated reds drop ~10–13% in linear light and greens/skies lift ~4–5.5%).

The LUTs in this folder pre-multiply the normalized S-Log3 RGB input by the exact inverse matrix `M709_inv @ M2020_fwd` before S-Log3 decoding to cancel that YCbCr matrix mismatch.

## 10 秒验证是否需要用此版本 / Quick 10-Second Check

在 Pr 22–24 里找一帧包含明显饱和红色或树叶绿色的画面，**暂不套任何 LUT**，打开 Lumetri RGB 分量示波器：
- 对比素材设为 `Rec. 709`（在 Rec.709 序列）与覆盖为 `Rec. 2100 PQ`（在 Rec.2100 PQ 序列）时的原始红/绿通道波形：
  - 若覆盖为 `Rec. 2100 PQ` 后，红/绿波形发生肉眼可见的跳动（红色压低、绿色微抬），请使用本目录的 **`Pr22OverrideFix`** 版本。
  - 若 Pr 版本的索尼 XAVC 解码器已自行按 Sony XML 的 `rec709` 解包、原始波形完全无变化，请直接使用标准版 `luts/65x65x65/`。
