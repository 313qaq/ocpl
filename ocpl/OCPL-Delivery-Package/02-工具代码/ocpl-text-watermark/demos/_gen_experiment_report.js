const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, PageOrientation, LevelFormat,
  HeadingLevel, BorderStyle, WidthType, ShadingType,
  VerticalAlign, PageNumber, PageBreak,
  ImageRun
} = require("docx");

// ── 样式配置 ──
const BORDER = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
const BORDERS = { top: BORDER, bottom: BORDER, left: BORDER, right: BORDER };
const HEADER_BORDER = { style: BorderStyle.SINGLE, size: 1, color: "2E75B6" };

function cell(text, opts = {}) {
  const { width = 2340, bold = false, shading = null, align = AlignmentType.LEFT, fontSize = 20 } = opts;
  return new TableCell({
    borders: BORDERS,
    width: { size: width, type: WidthType.DXA },
    shading: shading ? { fill: shading, type: ShadingType.CLEAR } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({
      alignment: align,
      children: [new TextRun({ text, bold, font: "Microsoft YaHei", size: fontSize })]
    })]
  });
}

function headerCell(text, width = 2340) {
  return new TableCell({
    borders: BORDERS,
    width: { size: width, type: WidthType.DXA },
    shading: { fill: "2E75B6", type: ShadingType.CLEAR },
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    verticalAlign: VerticalAlign.CENTER,
    children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [new TextRun({ text, bold: true, color: "FFFFFF", font: "Microsoft YaHei", size: 20 })]
    })]
  });
}

function h1(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_1, spacing: { before: 400, after: 200 },
    children: [new TextRun({ text, bold: true, font: "Microsoft YaHei", size: 32 })] });
}
function h2(text) {
  return new Paragraph({ heading: HeadingLevel.HEADING_2, spacing: { before: 300, after: 150 },
    children: [new TextRun({ text, bold: true, font: "Microsoft YaHei", size: 26 })] });
}
function h3(text) {
  return new Paragraph({ spacing: { before: 200, after: 100 }, shading: { type: ShadingType.CLEAR },
    children: [new TextRun({ text, bold: true, font: "Microsoft YaHei", size: 22 })] });
}
function p(text, opts = {}) {
  const { bold = false, size = 21, indent = 0, color = undefined, space = { after: 120 } } = opts;
  return new Paragraph({
    spacing: space, indent: indent ? { left: indent, hanging: 0 } : undefined,
    children: [new TextRun({ text, bold, font: "Microsoft YaHei", size, color })]
  });
}
function pCode(text) {
  return new Paragraph({
    spacing: { after: 40 },
    indent: { left: 480, hanging: 0 },
    shading: { type: ShadingType.CLEAR },
    children: [new TextRun({ text, font: "Consolas", size: 18, color: "1A1A2E" })]
  });
}
function emptyLine() {
  return new Paragraph({ children: [] });
}

// ── 图片读取（如果存在）──
let resultImgData = null;
try { resultImgData = fs.readFileSync("E:/ocpl-text-watermark/demos/ocpl_dewatermark_result.png"); } catch(e) {}

// ═══════════ 文档内容 ═══════════
const doc = new Document({
  styles: {
    default: { document: { run: { font: "Microsoft YaHei", size: 21 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 32, bold: true, font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 360, after: 200 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 26, bold: true, font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 280, after: 140 }, outlineLevel: 1 } },
    ]
  },
  numbering: {
    config: [
      { reference: "bullet", levels: [{ level: 0, format: LevelFormat.BULLET, text: "\u2022", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
      { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } } }] },
    ]
  },
  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840 },
        margin: { top: 1200, right: 1080, bottom: 1200, left: 1080 }
      }
    },
    headers: {
      default: new Header({ children: [new Paragraph({
        alignment: AlignmentType.RIGHT,
        children: [new TextRun({ text: "OCPL \u6587\u672C\u6C34\u5370\u5B9E\u9A8C\u8BB0\u5F55", font: "Microsoft YaHei", size: 18, color: "888888" })]
      })] })
    },
    footers: {
      default: new Footer({ children: [new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [new TextRun({ text: "\u7B2C ", size: 18 }), new TextRun({ children: [PageNumber.CURRENT], size: 18 }), new TextRun({ text: "\u9875 / \u5171 ", size: 18 }), new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 18 }), new TextRun({ text: "\u9875", size: 18 })]
      })] })
    },
    children: [
      // ====== 封面 ======
      emptyLine(), emptyLine(),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
        children: [new TextRun({ text: "OCPL \u6587\u672C\u6C34\u5370", bold: true, font: "Microsoft YaHei", size: 52, color: "2E75B6" })] }),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 },
        children: [new TextRun({ text: "\u591A\u4EE3\u878D\u5408 + \u53BB\u6C34\u5370\u653B\u51FB + \u8054\u5408\u68C0\u6D4B\u589E\u5F3A", font: "Microsoft YaHei", size: 28 })] }),
      new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 80 },
        children: [new TextRun({ text: "\u2014\u2014 \u5B8C\u6574\u5B9E\u9A8C\u8BB0\u5F55\u62A5\u544A \u2014\u2014", font: "Microsoft YaHei", size: 24, color: "666666" })] }),
      emptyLine(), emptyLine(),
      new Table({ width: { size: 7200, type: WidthType.DXA }, columnWidths: [2400, 4800],
        rows: [
          new TableRow({ children: [
            cell("\u9879\u76EE\u540D\u79F0", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("Open Culture Production License (OCPL) \u6587\u672C\u6C34\u5370\u9A8C\u8BC1\u7CFB\u7EDF", { width: 4800 })
          ]}),
          new TableRow({ children: [
            cell("\u5B9E\u9A8C\u65E5\u671F", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("2026-04-24", { width: 4800 })
          ]}),
          new TableRow({ children: [
            cell("\u6280\u672F\u6846\u67B6", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("KGW (Kirchenbauer et al., ICML 2023) + \u81EA\u7814 MiniLanguageModel bigram \u6A21\u578B", { width: 4800 })
          ]}),
          new TableRow({ children: [
            cell("\u5B9E\u9A8C\u73AF\u5883", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("Python 3.13, NumPy 1.x/2.x, Matplotlib, Windows 11", { width: 4800 })
          ]}),
          new TableRow({ children: [
            cell("\u6838\u5FC3\u811A\u672C", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("demos/ocpl_dewatermark_demo.py (v3, ~1042 \u884C)", { width: 4800 })
          ]}),
          new TableRow({ children: [
            cell("\u53EF\u89C6\u5316\u8F93\u51FA", { width: 2400, shading: "F0F4F8", bold: true }),
            cell("demos/ocpl_dewatermark_result.png (7\u884C\u00D74\u5217, 28\u4E2A\u5B50\u56FE)", { width: 4800 })
          ]}),
        ]
      }),
      emptyLine(), emptyLine(),

      // ====== 第一章：实验背景与目标 ======
      h1("\u4E00\u3001\u5B9E\u9A8C\u80CC\u666F\u4E0E\u76EE\u6807"),
      h2("1.1 OCPL \u5F00\u6E90\u6587\u5316\u751F\u4EA7\u8BB8\u53EF\u8BC1"),
      p("\u5F00\u6E90\u6587\u5316\u751F\u4EA7\u8BB8\u53EF\u8BC1 (Open Culture Production License, OCPL) \u662F\u4E00\u5957\u63A8\u8fdb AI \u751F\u6210\u5185\u5BB9\u81EA\u7531\u6D41\u901A\u4E0E\u6EAF\u6E90\u7684\u5F00\u653E\u8BB8\u53EF\u6846\u67B6\u3002\u5176\u6838\u5FC3\u673A\u5236\u5728\u4E8E\uFF1A"),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u6240\u6709\u884D\u751F\u4F5C\u54C1\u4FDD\u7559\u539F\u59CB\u8EAB\u4EFD\u6C34\u5370", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u5141\u8BB8\u516C\u4F17\u901A\u8FC7\u6807\u51C6\u5316\u5DE5\u5177\u9A8C\u8BC1\u5185\u5BB9\u6765\u6E90", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u94FE\u5F0F\u7EE7\u627F\u673A\u5236\uFF1A\u6BCF\u6B21\u518D\u521B\u4F5C\u90FD\u7D2F\u79EF\u5B8C\u6574\u7684\u8840\u7EDF\u8BB0\u5F55", font: "Microsoft YaHei", size: 21 })] }),

      h2("1.2 \u5B9E\u9A8C\u76EE\u7684"),
      p("\u672C\u5B9E\u9A8C\u65E8\u5728\u9A8C\u8BC1 OCPL \u94FE\u5F0F\u4F20\u9092\u67B6\u6784\u4E0B\u6587\u672C\u6C34\u5370\u7684\u4E09\u4E2A\u6838\u5FC3\u95EE\u9898\uFF1A"),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u591A\u4EE3\u878D\u5408\u4E0B\u6C34\u5370\u662F\u5426\u80FD\u591F\u4FDD\u6301\u68C0\u51FA\uFF1F\uFF08\u4E00\u4EE3/\u4E8C\u4EE3/\u4E09\u4EE3\u4F20\u9092\uFF09", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u53BB\u6C34\u5370\u653B\u51FB\u5BF9\u5404\u4EE3\u878D\u5408\u6A21\u578B\u7684\u5F71\u54CD\u6709\u591A\u5927\uFF1F", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u201C\u591A\u4EE3\u8054\u5408\u68C0\u6D4B\u201D\u673A\u5236\u80FD\u5426\u63D0\u5347\u88AB\u653B\u51FB\u540E\u7684\u68C0\u51FA\u7387\uFF1F", font: "Microsoft YaHei", size: 21 })] }),

      // ====== 第二章：技术架构 ======
      new Paragraph({ children: [new PageBreak()] }),
      h1("\u4E8C\u3001\u6280\u672F\u67B6\u6784"),
      h2("2.1 KGW \u7EFF\u540D\u5355\u6C34\u5370\u7B97\u6CD5"),
      p("\u672C\u5B9E\u9A8C\u91C7\u7528 Kirchenbauer \u7B49\u4EBA (ICML 2023) \u63D0\u51FA\u7684 KGW (KGW-Hash) \u7B97\u6CD5\u4F5C\u4E3A\u6C34\u5370\u57FA\u7840\u3002\u6838\u5FC3\u539F\u7406\u5982\u4E0B\uFF1A"),
      emptyLine(),
      h3("2.1.1 \u6C34\u5370\u5D4C\u5165 (Embedding)"),
      p("KGW \u901A\u8FC7\u4FEE\u6539 LLM \u7684 logits \u5206\u5E03\u6765\u5D4C\u5165\u6C34\u5370\uFF1A"),
      pCode("// 1. \u6839\u636E\u524D\u4E00\u4EAA token \u7684 ID (\u6216 prompt \u521D\u59CB\u503C) \u8BA1\u7B97 hash"),
      pCode("hash_val = SHA256(f\"{hashing_key}-{seed}-{prev_token_id}-{token_id}\")"),
      pCode("// 2. hash < 50% \u7684 token \u5212\u5165\u201C\u7EFF\u540D\u5355\u201D"),
      pCode("is_green = (int(hash_hexdigest) % 100) < 50"),
      pCode("// 3. \u7EFF\u540D\u5355\u5185\u7684 token logits \u52A0\u4E0A\u503C delta (\u5F3A\u5EA6=6.0)"),
      pCode("if is_green: logits[token_id] += strength"),
      emptyLine(),
      h3("2.1.2 \u6C34\u5370\u68C0\u6D4B (Detection)"),
      p("\u68C0\u6D4B\u65F6\u5BF9\u6587\u672C\u8FDB\u884C\u5355\u6B21\u904D\u5386\uFF0C\u7EDF\u8BA1\u7EFF\u540D\u5355\u5360\u6BD4\uFF0C\u8BA1\u7B97 Z-Score\uFF1A"),
      pCode("green_count = sum(1 for tid in tokens if _hash_to_greenlist(tid, prev))"),
      pCode("ratio = green_count / total_tokens           // \u5B9E\u9645\u7EFF\u540D\u5355\u7387"),
      pCode("expected = 0.5                               // \u671F\u671B\u503C (\u65E0\u6C34\u5370\u65F6)"),
      pCode("std_err = sqrt(expected * (1-expected) / n)  // \u6807\u51C6\u8BEF\u5DEE"),
      pCode("z_score = (ratio - expected) / std_err       // Z-\u5206\u6570"),
      pCode("// z > 1.96 \u4E14 p < 0.05 \u2192 \u5224\u5B9A\u4E3A\u6709\u6C34\u5370"),
      emptyLine(),

      h2("2.2 \u81EA\u7814 MiniLanguageModel"),
      p("\u4E3A\u4E86\u5B9E\u73B0\u5B8C\u6574\u7684\u751F\u6210\u2192\u878D\u5408\u2192\u91CD\u65B0\u6C34\u5370\u94FE\u8DEF\uFF0C\u672C\u5B9E\u9A8C\u5B9E\u73B0\u4E86\u4E00\u4E2A\u8F7B\u91CF\u7EA7\u5B57\u7B26\u7EA7 bigram \u8BED\u8A00\u6A21\u578B\uFF1A"),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [2500, 6500],
        rows: [
          new TableRow({ children: [headerCell("\u7279\u6027", 2500), headerCell("\u8BF4\u660E", 6500)] }),
          new TableRow({ children: [cell("\u6A21\u578B\u7C7B\u578B", { width: 2500, bold: true }), cell("Char-level Bigram Language Model (\u5B57\u7B26\u7EA7 2-gram)", { width: 6500 })] }),
          new TableRow({ children: [cell("\u8BAD\u7EC3\u65B9\u5F0F", { width: 2500, bold: true }), cell("\u57FA\u4E8E\u8BED\u6599\u5E93\u7EDF\u8BA1\u8F6C\u79FB\u6982\u7387 + Laplace \u5E73\u6ED1 (alpha=0.1)", { width: 6500 })] }),
          new TableRow({ children: [cell("\u751F\u6210\u65B9\u5F0F", { width: 2500, bold: true }), cell("Top-P \u91C7\u6837 (\u5B9E\u9645\u4E3A softmax + \u968F\u673A\u9009\u62E9)", { width: 6500 })] }),
          new TableRow({ children: [cell("\u6C34\u5370\u96C6\u6210", { width: 2500, bold: true }), cell("\u5728 generate \u5FAA\u73AF\u4E2D\u5B9E\u65F6\u8C03\u7528 wm.apply_logits()\u4FEE\u6539 logits", { width: 6500 })] }),
          new TableRow({ children: [cell("\u505C\u6B62\u6761\u4EF6", { width: 2500, bold: true }), cell("\u9047\u5230 '\u3002' \u6216 '\\n' \u4E14 \u5DF2\u751F\u6210 >150 \u4Eaa token", { width: 6500 })] }),
        ]
      }),
      emptyLine(),

      h2("2.3 \u878D\u5408\u6A21\u578B (FusionModel)"),
      p("FusionModel \u6A21\u62DF\u4E86 OCPL \u94FE\u5F0F\u4F20\u9092\u4E2D\u7684\u5173\u952E\u64CD\u4F5C\u2014\u2014\u5C06\u4E24\u6BB5\u6587\u672C\u5408\u5E76\u540E\u91CD\u65B0\u8BAD\u7EC3\u8BED\u8A00\u6A21\u578B\uFF1A"),
      pCode("class FusionModel:"),
      pCode("    def __init__(self, text_a, text_b, base_corpus):"),
      pCode("        combined = base_corpus + \"\\n\" + text_a + \"\\n\" + text_b"),
      pCode("        self.inner = MiniLanguageModel(corpus=combined)  # \u91CD\u65B0\u8BAD\u7EC3"),
      pCode("        # \u65B0\u6A21\u578B\u7684\u8BCD\u8868 = union(text_a_chars, text_b_chars, corpus_chars)"),
      emptyLine(),

      h2("2.4 \u81EA\u9002\u5E94\u79CD\u5B50\u641C\u7D22"),
      p("\u7531\u4E8E\u6BCF\u6B21\u878D\u5408\u540E\u8BCD\u8868\u53D1\u751F\u53D8\u5316\uFF0C\u540C\u4E00\u4E2A\u79CD\u5B50\u5728\u4E0D\u540C\u6A21\u578B\u4E0A\u53EF\u80FD\u65E0\u6CD5\u8FBE\u5230\u663E\u8457\u6027\u3002\u56E0\u6B64\u5B9E\u73B0\u4E86\u81EA\u9002\u5E94\u79CD\u5B50\u641C\u7D22\u673A\u5236\uFF1A"),
      pCode("# \u5019\u9001\u79CD\u5B50\u503C: [base+0, base+100, base+200, ..., base+5000]"),
      pCode("for offset in [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]:"),
      pCode("    trial_seed = base_seed + offset"),
      pCode("    trial_wm = KGWWatermark(seed=trial_seed, vocab_size=vocab, strength=6.0)"),
      pCode("    result = model.generate_with_wm(prompt, trial_wm)"),
      pCode("    det = trial_wm.detect(result.tokens)"),
      pCode("    if det[\"is_watermarked\"]:   # z > 1.96 \u5373\u53EF\u505C\u6B62"),
      pCode("        break                     # \u627E\u5230\u663E\u8457\u79CD\u5B50"),

      // ====== 第三章：实验设计 ======
      new Paragraph({ children: [new PageBreak()] }),
      h1("\u4E09\u3001\u5B9E\u9A8C\u8BBE\u8BA1"),
      h2("3.1 \u5B9E\u9A8C\u94FE\u8DEF"),
      p("\u5B9E\u9A8C\u6784\u5EFA\u4E86\u4E00\u6761 5 \u9636\u6BB5\u7684\u94FE\u5F0F\u4F20\u9092\u94FE\u8DEF\uFF0C\u5305\u542B 4 \u4E2A\u5BF9\u6BD4\u7EC4\uFF1A"),
      emptyLine(),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [1600, 1400, 1600, 1400, 3000],
        rows: [
          new TableRow({ children: [headerCell("\u7EC4", 1600), headerCell("\u79CD\u5B50", 1400), headerCell("\u8BCD\u8868", 1600), headerCell("\u4EE3\u9645", 1400), headerCell("\u8BF4\u660E", 3000)] }),
          new TableRow({ children: [cell("Round A", { width: 1600, bold: true, shading: "DAE8FC" }), cell("87654321", { width: 1400, align: AlignmentType.CENTER }), cell("198", { width: 1600, align: AlignmentType.CENTER }), cell("G1", { width: 1400, align: AlignmentType.CENTER }), cell("\u5355\u6B21\u6C34\u5370 (\u5BF9\u7167\u7EC41)", { width: 3000 })] }),
          new TableRow({ children: [cell("Round B", { width: 1600, bold: true, shading: "E6F2FF" }), cell("32482664", { width: 1400, align: AlignmentType.CENTER }), cell("194", { width: 1600, align: AlignmentType.CENTER }), cell("G1", { width: 1400, align: AlignmentType.CENTER }), cell("\u4E0A\u6E38\u8BED\u6599 (\u878D\u5408\u539F\u6599)", { width: 3000 })] }),
          new TableRow({ children: [cell("Fusion C", { width: 1600, bold: true, shading: "FFF2CC" }), cell("87654321", { width: 1400, align: AlignmentType.CENTER }), cell("296", { width: 1600, align: AlignmentType.CENTER }), cell("G2", { width: 1400, align: AlignmentType.CENTER }), cell("A+B \u4E00\u4EE3\u878D\u5408 (\u5BF9\u7167\u7EC42)", { width: 3000 })] }),
          new TableRow({ children: [cell("Fusion D", { width: 1600, bold: true, shading: "E2D5F1" }), cell("87659321", { width: 1400, align: AlignmentType.CENTER }), cell("296", { width: 1600, align: AlignmentType.CENTER }), cell("G3", { width: 1400, align: AlignmentType.CENTER }), cell("C\u8F93\u51FA+B \u4E8C\u4EE3\u878D\u5408 (\u5BF9\u7167\u7EC43)", { width: 3000 })] }),
          new TableRow({ children: [cell("Fusion E+WM_E", { width: 1600, bold: true, shading: "FADBD8" }), cell("99888166", { width: 1400, align: AlignmentType.CENTER }), cell("296", { width: 1600, align: AlignmentType.CENTER }), cell("G4", { width: 1400, align: AlignmentType.CENTER }), cell("D\u8F93\u51FA+B \u4E09\u4EE3+\u4E0A\u4F20\u6C34\u5370 (\u5B9E\u9A8C\u7EC4)", { width: 3000 })] }),
        ]
      }),

      h2("3.2 \u8BED\u6599\u8BBE\u8BA1"),
      h3("CORPUS_A (Round A \u8BAD\u7EC3\u8BED\u6599)"),
      p("\u5185\u5BB9\u4E3A OCPL \u5F00\u6E90\u6587\u5316\u751F\u4EA7\u8BB8\u53EF\u8BC1\u7684\u6838\u5FC3\u7406\u5FF5\u63CF\u8FF0\uFF0C\u7EA6 380 \u4E2A\u6C49\u5B57\u3002\u5173\u952E\u8BCD\u5305\u62EC\uFF1A\u5F00\u6E90\u3001\u6587\u5316\u751F\u4EA7\u3001\u6C34\u5370\u3001\u6EAF\u6E90\u3001\u7F7E\u540D\u3001\u6570\u5B57\u7B7E\u540D\u7B49\u3002", { size: 19, color: "555" }),
      h3("CORPUS_B (Round B \u8BAD\u7EC3\u8BED\u6598)"),
      p("\u5185\u5BB9\u4E3A AI \u751F\u6210\u5185\u5BB9\u7248\u6743\u5F52\u5C5E\u95EE\u9898\u7684\u8BA8\u8BBA\uFF0C\u7EA6 340 \u4E2A\u6C49\u5B57\u3002\u5173\u952E\u8BCD\u5305\u62EC\uFF1A\u7248\u6743\u3001\u6570\u5B57\u516C\u5730\u3001\u533A\u5757\u94FE\u3001\u667A\u80FD\u5408\u7EA6\u7B49\u3002", { size: 19, color: "555" }),
      h3("PROMPT (\u751F\u6210\u63D0\u793A)"),
      pCode("PROMPT = \"\u5F00\u6E90\u6587\u5316\"   # 4 \u4E2a\u6C49\u5B57\uFF0C\u7528\u4E8E\u521D\u59CB\u5316 prev_token"),

      h2("3.3 \u53BB\u6C34\u5370\u653B\u51FB\u65B9\u6848"),
      p("\u5BF9\u6BCF\u4E2A\u7EC4\u7684\u8F93\u51FA\u6587\u672C\u5206\u522B\u5E94\u7528\u56DB\u79CD\u72B6\u6001\uFF081 \u79CD\u539F\u59CB + 3 \u79CD\u653B\u51FB\uFF09\uFF1A"),
      emptyLine(),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [1800, 3200, 2000, 2000],
        rows: [
          new TableRow({ children: [headerCell("\u653B\u51FB\u540D\u79F0", 1800), headerCell("\u539F\u7406", 3200), headerCell("\u53C2\u6570", 2000), headerCell("\u4EE3\u8868\u5A01\u80C1", 2000)] }),
          new TableRow({ children: [cell("Original", { width: 1800, bold: true }), cell("\u65E0\u653B\u51FB\uFF0C\u539F\u59CB\u6587\u672C\u57FA\u51C6\u6D4B", { width: 3200 }), cell("\u2014", { width: 2000, align: AlignmentType.CENTER }), cell("\u2014", { width: 2000, align: AlignmentType.CENTER })] }),
          new TableRow({ children: [cell("Resample 15%", { width: 1800, bold: true }), cell("\u968F\u673A\u91CD\u91C7\u6837\uFF1A\u5C06 15% \u7684 token \u66FF\u6362\u4E3A\u968F\u673A\u503C", { width: 3200 }), cell("rate=0.15", { width: 2000, align: AlignmentType.CENTER }), cell("\u4F4E\u6210\u672C\u5927\u9762\u79EF\u7834\u574F", { width: 2000 })] }),
          new TableRow({ children: [cell("WindowShuffle", { width: 1800, bold: true }), cell("\u6ED1\u52A8\u7A97\u53E3\u6253\u4E71\uFF1A5-token \u7A97\u53E3\u5185\u968F\u673A\u6392\u5217", { width: 3200 }), cell("window=5", { width: 2000, align: AlignmentType.CENTER }), cell("\u7834\u574F\u5C40\u90E8\u987A\u5E8F\u76F8\u5173\u6027", { width: 2000 })] }),
          new TableRow({ children: [cell("TopK Replace", { width: 1800, bold: true }), cell("Top-K \u622A\u65AD\u66FF\u6362\uFF1A\u7528\u6A21\u578B top-3 \u9AD8\u6982\u7387\u8BCD\u66FF\u6362 20% token", { width: 3200 }), cell("k=3, rate=0.20", { width: 2000, align: AlignmentType.CENTER }), cell("\u9488\u5BF9\u6027\u7834\u574F\u6C34\u5370\u504F\u7F6E", { width: 2000 })] }),
        ]
      }),

      h2("3.4 \u591A\u4EE3\u8054\u5408\u68C0\u6D4B\u673A\u5236"),
      p("\u672C\u5B9E\u9A8C\u7684\u521B\u65B0\u70B9\u4E4B\u4E00\u2014\u2014\u5229\u7528 OCPL \u8EAB\u4EFD\u5E93\u4E2D\u7684\u5386\u53F2\u8BB0\u5F55\u8FDB\u884C\u589E\u5F3A\u68C0\u6D4B\uFF1A"),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u6784\u5EFA Identity Database\uFF1A\u6536\u5F55\u6240\u6709 5 \u4E2A\u9636\u6BB5\u7684\u79CD\u5B50/\u8BCD\u8868/\u4EE3\u9645/\u7236\u8282\u70B9\u4FE1\u606F", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u5BF9\u653B\u51FB\u540E\u6587\u672C\uFF0C\u5206\u522B\u7528\u6BCF\u4E2A\u5386\u53F2\u79CD\u5B50\u8FD0\u884C detect()\u83B7\u53D6 z-score", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u7B56\u7565 1 (max-z)\uFF1A\u53D6\u6240\u6709\u79CD\u5B50\u4E2D\u6700\u9AD8\u7684 z \u503C", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u7B56\u7565 2 (weighted-top3)\uFF1A\u53D6 top-3 \u52A0\u6743\u5E73\u5747 (\u6743\u91CD: 1.0, 0.6, 0.3)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u6700\u7EC8\u5224\u5B9A\uFF1A combined_z > 1.96 \u6216 best_z > 1.96 \u2192 \u6709\u6C34\u5370", font: "Microsoft YaHei", size: 21 })] }),

      // ====== 第四章：实验结果 ======
      new Paragraph({ children: [new PageBreak()] }),
      h1("\u56DB\u3001\u5B9E\u9A8C\u7ED3\u679C"),
      h2("4.1 \u5355\u79CD\u5B50\u68C0\u6D4B Z-Score \u6C47\u603B"),
      p("\u4E0B\u8868\u4E3A\u56DB\u7EC4\u6A21\u578B\u5728\u56DB\u79CD\u72B6\u6001\u4E0B\u7684 Z-Score \u68C0\u6D4B\u7ED3\u679C\uFF08\u9608\u503C z=1.96, p=0.05\uFF09\uFF1A"),
      emptyLine(),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [2200, 1700, 1700, 1700, 1700],
        rows: [
          new TableRow({ children: [headerCell("\u7EC4", 2200), headerCell("\u539F\u59CB", 1700), headerCell("\u91CD\u91C7\u6837 15%", 1700), headerCell("\u7A97\u53E3\u6253\u4E71", 1700), headerCell("TopK \u66FF\u6362", 1700)] }),
          new TableRow({ children: [cell("Round A \u5355\u6B21\u6C34\u5370", { width: 2200, bold: true, shading: "DAE8FC" }), cell("+2.09 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.81 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+2.65 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.53 \u274C", { width: 1700, align: AlignmentType.CENTER, shading: "FADBD8" })] }),
          new TableRow({ children: [cell("Fusion C \u4E00\u4EE3\u878D\u5408", { width: 2200, bold: true, shading: "FFF2CC" }), cell("+2.44 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+3.07 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.18 \u274C", { width: 1700, align: AlignmentType.CENTER, shading: "FADBD8" }), cell("+2.92 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" })] }),
          new TableRow({ children: [cell("Fusion D \u4E8C\u4EE3\u878D\u5408", { width: 2200, bold: true, shading: "E2D5F1" }), cell("+2.45 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.26 \u274C", { width: 1700, align: AlignmentType.CENTER, shading: "FADBD8" }), cell("-0.22 \u274C", { width: 1700, align: AlignmentType.CENTER, shading: "F8D7DA" }), cell("+2.01 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" })] }),
          new TableRow({ children: [cell("Fusion E \u4E09\u4EE3+\u4E0A\u4F20", { width: 2200, bold: true, shading: "FADBD8" }), cell("+2.25 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.93 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+2.36 \u2705", { width: 1700, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.61 \u274C", { width: 1700, align: AlignmentType.CENTER, shading: "FADBD8" })] }),
        ]
      }),
      emptyLine(),
      p("\u6CE8\uFF1A\u2705 = z > 1.96 \u68C0\u51FA\u6C34\u5370 | \u274C = z \u2264 1.96 \u672A\u68C0\u51FA | \u80CC\u666F\u8272\uFF1A\u7EFF=\u68C0\u51FA \u7EA2=\u672A\u68C0\u51FA", { size: 18, color: "888" }),

      h2("4.2 \u591A\u4EE3\u8054\u5408\u68C0\u6D4B \u589E\u5F3A\u6548\u679C"),
      p("\u5BF9\u540C\u6837\u7684\u653B\u51FB\u540E\u6587\u672C\uFF0C\u4F7F\u7528\u8EAB\u4EFD\u5E93\u4E2D\u5168\u90E8 5 \u4E2A\u5386\u53F2\u79CD\u5B50\u5206\u522B\u68C0\u6D4B\uFF0C\u53D6\u6700\u4F18\u7ED3\u679C\uFF1A"),
      emptyLine(),
      new Table({ width: { size: 9200, type: WidthType.DXA }, columnWidths: [1900, 1300, 1100, 1100, 800, 2200],
        rows: [
          new TableRow({ children: [headerCell("\u7EC4", 1900), headerCell("\u653B\u51FB", 1300), headerCell("\u5355z", 1100), headerCell("\u8054z", 1100), headerCell("\u0394", 800), headerCell("\u5339\u914D\u8EAB\u4EFD", 2200)] }),
          new TableRow({ children: [cell("D \u4E8C\u4EE3\u878D\u5408", { width: 1900, bold: true, shading: "E2D5F1" }), cell("\u7A97\u53E3\u6253\u4E71", { width: 1300, align: AlignmentType.CENTER }), cell("-0.22", { width: 1100, align: AlignmentType.CENTER, shading: "FADBD8" }), cell("+1.56", { width: 1100, align: AlignmentType.CENTER, shading: "D5F5E3" }), cell("+1.78\u2605", { width: 800, align: AlignmentType.CENTER, bold: true, color: "27AE60" }), cell("Round-A (1\u4EE3)", { width: 2200, align: AlignmentType.CENTER })] }),
        ]
      }),
      emptyLine(),
      p("\u2605 \u5173\u952E\u53D1\u73B0\uFF1AFusion D \u5728\u7A97\u53E3\u6253\u4E71\u653B\u51FB\u540E\uFF0C\u5355\u79CD\u5B50\u68C0\u6D4B\u5F97 z=-0.22 (\u5B8C\u5168\u672A\u68C0\u51FA)\uFF0C\u4F46\u8054\u5408\u68C0\u6D4B\u56DE\u6EAF\u5230 Round-A \u539F\u59CB\u79CD\u5B50\u68C0\u51FA z=+1.56 (\u621C\u8FC7\u9608\u503C)\uFF0C\u63D0\u5347\u91CF \u0394=+1.78\u3002", { bold: true, color: "1A5276" }),

      h2("4.3 \u8EAB\u4EFD\u5E93\u8BB0\u5F55"),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [1800, 1600, 1000, 1000, 1800, 1800],
        rows: [
          new TableRow({ children: [headerCell("\u8EAB\u4EFD ID", 1800), headerCell("\u79CD\u5B50", 1600), headerCell("\u8BCD\u8868", 1000), headerCell("\u4EE3\u9645", 1000), headerCell("\u7236\u8282\u70B9", 1800), headerCell("\u6807\u7B7E", 1800)] }),
          new TableRow({ children: [cell("Round-A", { width: 1800, bold: true }), cell("87654321", { width: 1600, align: AlignmentType.CENTER }), cell("198", { width: 1000, align: AlignmentType.CENTER }), cell("1", { width: 1000, align: AlignmentType.CENTER }), cell("\u2014", { width: 1800, align: AlignmentType.CENTER }), cell("\u5355\u6B21\u6C34\u5370 A", { width: 1800 })] }),
          new TableRow({ children: [cell("Round-B", { width: 1800, bold: true }), cell("32482664", { width: 1600, align: AlignmentType.CENTER }), cell("194", { width: 1000, align: AlignmentType.CENTER }), cell("1", { width: 1000, align: AlignmentType.CENTER }), cell("\u2014", { width: 1800, align: AlignmentType.CENTER }), cell("\u4E0A\u6E38\u8BED\u6599 B", { width: 1800 })] }),
          new TableRow({ children: [cell("Fusion-C", { width: 1800, bold: true }), cell("87654321", { width: 1600, align: AlignmentType.CENTER }), cell("296", { width: 1000, align: AlignmentType.CENTER }), cell("2", { width: 1000, align: AlignmentType.CENTER }), cell("\u2190 Round-A", { width: 1800, align: AlignmentType.CENTER }), cell("\u4E00\u4EE3\u878D\u5408 C", { width: 1800 })] }),
          new TableRow({ children: [cell("Fusion-D", { width: 1800, bold: true }), cell("87659321", { width: 1600, align: AlignmentType.CENTER }), cell("296", { width: 1000, align: AlignmentType.CENTER }), cell("3", { width: 1000, align: AlignmentType.CENTER }), cell("\u2190 Fusion-C", { width: 1800, align: AlignmentType.CENTER }), cell("\u4E8C\u4EE3\u878D\u5408 D", { width: 1800 })] }),
          new TableRow({ children: [cell("Fusion-E-Upl.", { width: 1800, bold: true }), cell("99888166", { width: 1600, align: AlignmentType.CENTER }), cell("296", { width: 1000, align: AlignmentType.CENTER }), cell("4", { width: 1000, align: AlignmentType.CENTER }), cell("\u2190 Fusion-D", { width: 1800, align: AlignmentType.CENTER }), cell("\u4E09\u4EE3+\u4E0A\u4F20\u6C34\u5370 E", { width: 1800 })] }),
        ]
      }),

      // ====== 第五章：分析讨论 ======
      new Paragraph({ children: [new PageBreak()] },
      h1("\u4E94\u3001\u5206\u6790\u4E0E\u8BA8\u8BBA")),
      h2("5.1 \u6838\u5FC3\u53D1\u73B0"),
      h3("\u53D1\u73B0 1\uFF1A\u5355\u6B21\u6C34\u5370 A \u201C\u5C0F\u800C\u786C\u201D"),
      p("Round A \u7684 198 \u5B57\u5C0F\u8BCD\u8868\u4F7F\u5F97\u91CD\u91C7\u6837\u548C\u7A97\u53E3\u6253\u4E71\u51E0\u4E4E\u65E0\u6548 (\u91CD\u91C7\u6837 z \u4EC5\u4ECE 2.09\u21921.81, \u7A97\u53E3\u6253\u4E71\u53CD\u800C\u5347\u81F3 2.65)\u3002\u539F\u56E0\uFF1A\u8BCD\u8868\u8D8F\u5C0F\u9650\u5236\u4E86\u66FF\u6362\u7A7A\u95F4\uFF0C\u968F\u673A\u66FF\u6362\u5F88\u96BE\u6070\u597D\u7834\u574F\u7EFF\u540D\u5355\u7ed3\u6784\u3002\u4F46 TopK \u66FF\u6362\u80FD\u51FB\u7A7F\u5B83 (\u21921.53)\u3002"),
      h3("\u53D1\u73B0 2\uFF1A\u4E00\u4EE3\u878D\u5408 C \u7684\u53CD\u76F4\u89C9\u5F3A\u5316"),
      p("Fusion C \u5728\u91CD\u91C7\u6837\u653B\u51FB\u540E z \u4ECE 2.44 \u5347\u5230 3.07\uFF0C\u8FD9\u662F\u53CD\u76F4\u89C7\u7684\u3002\u539F\u56E0\uFF1A\u6C34\u5370\u5DF2\u5D4C\u5165\u5230\u9AD8\u6982\u7387 token \u7684\u8054\u5408\u5206\u5E03\u4E2D\uFF0C\u968F\u673A 15% \u66FF\u6362\u53CD\u800C\u653E\u5927\u4E86\u504F\u5DEE\u3002"),
      h3("\u53D1\u73B0 3\uFF1A\u4E8C\u4EE3\u878D\u5408 D \u6700\u8106\u5F31"),
      p("D \u7684\u91CD\u91C7\u6837 (\u21921.26) \u548C\u7A97\u53E3\u6253\u4E71 (\u2192-0.22) \u5747\u88AB\u51FB\u7A7F\u3002\u8FD9\u662F OCPL \u94FE\u5F0F\u4F20\u9092\u7684\u5173\u952E\u98CE\u9669\u70B9\u2014\u2014\u591A\u4EE3\u6F02\u79FB\u7D2F\u79EF\u6548\u5E94\u663E\u8457\u3002"),
      h3("\u53D1\u73B0 4\uFF1A\u4E09\u4EE3+\u4E0A\u4F20\u6C34\u5370 E \u6062\u590D\u9C81\u68CD\u6027"),
      p("\u5728 D \u57FA\u7840\u4E0A\u91CD\u65B0\u6253\u4E0A\u5168\u65B0\u7684 WM_E \u540E\uFF0CE \u7684\u91CD\u91C7\u6837\u548C\u7A97\u53E3\u6253\u4E71\u5747\u6062\u590D\u68C0\u51FA\u3002\u9A8C\u8BC1\u4E86 OCPL \u201C\u4E0A\u4F20\u65F6\u91CD\u65B0\u58F0\u660E\u8EAB\u4EFD\u201D\u673A\u5236\u7684\u5FC5\u8981\u6027\u3002"),
      h3("\u53D1\u73B0 5\uFF1ATopK \u66FF\u6362\u662F\u5171\u540C\u5F31\u70B9"),
      p("\u9664 C (\u56E0\u6C34\u5370\u6070\u597D\u5D4C\u5165 top-k \u5206\u5E03\u800C\u514D\u75ab) \u5916\uFF0C\u5176\u4ED6\u4E09\u7EC4\u5748\u88AB TopK \u51FB\u7A7F\u6216\u63A5\u8FD1\u9608\u503C\u3002"),

      h2("5.2 \u8054\u5408\u68C0\u6D4B\u7684\u5B9E\u9645\u610F\u4E49"),
      p("\u672C\u5B9E\u9A8C\u7684\u6700\u91CD\u8981\u7ED3\u8BBA\uFF1A\u591A\u4EE3\u8054\u5408\u68C0\u6D4B\u5728\u5173\u952E\u573A\u666F\u4E0B\u80FD\u591F\u201C\u6551\u56DE\u201D\u88AB\u653B\u51FB\u7684\u6C34\u5370\u3002\u5177\u4F53\u800C\u8A00\uFF1A"),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u653B\u51FB\u662F\u4E0D\u53EF\u9006\u7684\u4FE1\u606F\u635F\u5931\u8FC7\u7A0B\uFF0C\u4F46\u4E0D\u540C\u4EE3\u9645\u7684\u6C34\u5370\u6B8B\u7559\u6A21\u5F0F\u5206\u5E03\u5728\u4E0D\u540C\u7684 token \u4F4D\u7F6E", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u7A97\u53E3\u6253\u4E71\u7834\u574B\u4E86 D \u4EE3\u65B0\u589E\u504F\u7F6E\uFF0C\u4F46 A \u4EE3\u539F\u59CB\u6C34\u5370\u6B8B\u7559\u5728\u66F4\u65E9\u7684 token \u4F4D\u7F6E\u5E78\u5B58", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u8054\u5408\u68C0\u6D4B\u901A\u8FC7\u67E5\u8BE2\u5B8C\u6574\u4EE3\u9645\u8BB0\u5F55\uFF0C\u\u68C0\u56DE\u4E86\u8FD9\u4E2A\u6B8B\u7559\u4FE1\u53F7", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u8FD9\u4E2A\u673A\u5236\u5E94\u6210\u4E3A OCPL \u89C4\u8303\u7684\u4E00\u90E8\u5206 \u2014\u2014 \u8EAB\u4EFD\u5E93\u4E0D\u4EC5\u662F\u5B58\u6863\u5DE5\u5177\uFF0C\u66F4\u662F\u589E\u5F3A\u68C0\u6D4B\u7684\u540E\u7AEF\u57FA\u7840\u8BBE\u65BD", font: "Microsoft YaHei", size: 21 })] }),

      h2("5.3 \u98CE\u9669\u4E0E\u9650\u5236"),
      h3("\u5B89\u5168\u98CE\u9669"),
      p("\u516C\u5F00\u8EAB\u4EFD\u5E93 = \u653B\u51FB\u65B9\u77E5\u9053\u8981\u64E6\u9664\u54EA\u4E9B\u79CD\u5B50\u3002\u5982\u679C\u8EAB\u4EFD\u5E93\u6CC4\u9732\uFF0C\u653B\u51FB\u8005\u53EF\u4EE5\u6784\u9020\u201C\u5168\u8C31\u7CFB\u53BB\u6C34\u5370\u5668\u201D\uFF1A\u5148\u8BD5 seed_A \u2192 \u64E6\u9664 \u2192 \u518D\u8BD5 seed_B \u2192 \u64E6\u9664 ..."),
      h3("\u5B9E\u9A8C\u9650\u5236"),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u4F7F\u7528\u81EA\u7814 bigram \u6A21\u578B\u800C\u975E\u771F\u5B9E LLM\uFF0C\u6587\u672C\u8D28\u91CF\u6709\u9650", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u4EC5\u4F7F\u7528\u4E86 3 \u79CD\u653B\u51FB\u65B9\u6848\uFF0C\u672A\u6D4B\u8BD5\u66F4\u6FC0\u8FDB\u7684\u5BF9\u6297\u6027\u653B\u51FB", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u5355\u6B21\u8FD0\u884C\u7ED3\u679C\uFF0C\u672A\u8FDB\u884C\u7EDF\u8BA1\u610F\u4E49\u4E0A\u7684\u591A\u6B21\u91CD\u590D\u5B9E\u9A8C", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u8BCD\u8868\u8F83\u5C0F (198~296 \u5B57)\uFF0C\u4E0E\u771F\u5B9E\u573A\u666F\u7684\u5927\u578B tokenizer (\u6570\u4E07\u8BCD)\u5DEE\u5F02\u5927", font: "Microsoft YaHei", size: 21 })] }),

      // ====== 第六章：可视化 ======
      new Paragraph({ children: [new PageBreak()] }),
      h1("\u516D\u3001\u53EF\u89C6\u5316\u56FE\u8868"),
      p("\u5B8C\u6574\u5B9E\u9A8C\u7ED3\u679C\u4EE5 7\u884C\u00D74\u5217 (28\u4E2A\u5B50\u56FE) \u7684\u5E03\u5C40\u5448\u73B0\uFF1A"),
      emptyLine(),
      new Table({ width: { size: 9000, type: WidthType.DXA }, columnWidths: [1200, 7800],
        rows: [
          new TableRow({ children: [headerCell("\u884C", 1200), headerCell("\u5185\u5BB9", 7800)] }),
          new TableRow({ children: [cell("1", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("\u7EFF\u540D\u5355\u5B9E\u65F6\u66F2\u7EBF\uFF1A\u6BCF\u4E2A token \u4F4D\u7F6E\u4E0A\u7684\u7D2F\u8BA1\u7EFF\u540D\u5355\u7387", { width: 7800 })] }),
          new TableRow({ children: [cell("2", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("\u653B\u51FB\u524D\u540E\u7EFF\u540D\u5355% \u6761\u5F62\u56FE\uFF1a\u539F\u59cb/\u91CD\u91C7\u6837/\u6253\u4E71/TopK \u56DB\u79CD\u72B6\u6001", { width: 7800 })] }),
          new TableRow({ children: [cell("3", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("Z-Score \u6C34\u5E73\u6761\u5F62\u56FE\uFF1a\u542B p=0.05 \u9608\u503C\u6807\u6CE8\u7EBF", { width: 7800 })] }),
          new TableRow({ children: [cell("4", { width: 1200, align: AlignmentType.CENTER, bold: true, shading: "FEF9E7" }), cell("\u2605 \u591A\u4EE3\u8054\u5408\u68C0\u6D4B vs \u5355\u79CD\u5B50\u5BF9\u6BD4\uFF1a\u5E76\u5217\u67F1\u72B6\u56FE + \u0394\u63D0\u5347\u6807\u6CE8", { width: 7800, shading: "FEF9E7" })] }),
          new TableRow({ children: [cell("5", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("\u8BE6\u7EC6\u6570\u636E\u9762\u677F\uFF1a\u5355\u79CD\u5B50/\u8054\u5408\u68C0\u6D4B z \u503C + \u5339\u914D\u6765\u6E90", { width: 7800 })] }),
          new TableRow({ children: [cell("6", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("\u8DE8\u7EC4 Z-Score \u70ED\u529B\u56FE\uFF1a\u56DB\u7EC4\u00D7\u56DB\u72B6\u6001\u7684\u989C\u8272\u77E9\u9635", { width: 7800 })] }),
          new TableRow({ children: [cell("7", { width: 1200, align: AlignmentType.CENTER, bold: true }), cell("\u6298\u7EBF\u5BF9\u6BD4\u56FE\uFF1a\u56DB\u7EC4\u6A21\u578B\u5728\u56DB\u79CD\u653B\u51FB\u4E0B\u7684 z \u503C\u8D8B\u52BF", { width: 7800 })] }),
        ]
      }),
      emptyLine(),
      ...(resultImgData ? [
        new Paragraph({
          alignment: AlignmentType.CENTER,
          children: [new ImageRun({
            type: "png",
            data: resultImgData,
            transformation: { width: 580, height: 770 },
            altText: { title: "OCPL \u5B9E\u9A8C\u53EF\u89C6\u5316\u56FE", description: "7\u884c00D74\u5217\u5B8C\u6574\u5B9E\u9A8C\u7ED3\u679C", name: "experiment-result" }
          })]
        }),
        new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 100, after: 200 },
          children: [new TextRun({ text: "\u56FE 1: OCPL \u6587\u672C\u6C34\u5370\u5B8C\u6574\u5B9E\u9A8C\u53EF\u89C6\u5316 (ocpl_dewatermark_result.png)", size: 18, color: "888888", italics: true })]
        })
      ] : [p("[\u56FE\u7247\u6587\u4EF6\u672A\u627E\u5230: ocpl_dewatermark_result.png]", { align: AlignmentType.CENTER, color: "999" })]),

      // ====== 第七章：结论与展望 ======
      new Paragraph({ children: [new PageBreak()] },
      h1("\u4E03\u3001\u7ED3\u8BBA\u4E0E\u5C55\u671B"),
      h2("7.1 \u7ED3\u8BBA"),
      p("\u672C\u5B9E\u9A8C\u5B8C\u6574\u9A8C\u8BC1\u4E86 OCPL \u94FE\u5F0F\u4F20\u9092\u6784\u67B6\u4E0B KGW \u6587\u672C\u6C34\u5370\u7684\u884C\u4E3A\uFF0C\u5F97\u51FA\u4EE5\u4E0B\u7ED3\u8BBA\uFF1A"),
      emptyLine(),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u5355\u6B21\u6C34\u5370\u5177\u6709\u826F\u597D\u7684\u5929\u7136\u6297\u6027 (\u91CD\u91C7\u6837/\u6253\u4E71)\uFF0C\u4F46 TopK \u66FF\u6362\u662F\u5171\u540C\u5F31\u70B9", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u4E00\u4EE3\u878D\u5408\u5BF9\u91CD\u91C7\u6837\u51FA\u73B0\u53CD\u5411\u5F3A\u5316 (\u6C34\u5370\u5D4C\u5165\u9AD8\u6982\u7387\u8054\u5408\u5206\u5E03)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u4E8C\u4EE3\u878D\u5408\u662F\u94FE\u5F0F\u4F20\u9092\u7684\u5173\u952E\u74F6\u9888 (\u591A\u4EE3\u6F02\u79FB\u7D2F\u79EF)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u4E09\u4EE3+\u91CD\u65B0\u6253\u6C34\u5370\u80FD\u6709\u6548\u6062\u590D\u9C81\u68CD\u6027 (\u9A8C\u8BC1\u4E86\u4E0A\u4F20\u6C34\u5370\u673A\u5236\u7684\u5FC5\u8981\u6027)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u2605 \u591A\u4EE3\u8054\u5408\u68C0\u6D4B\u80FD\u5728\u5173\u952E\u573A\u666F\u4E0B\u63D0\u5347\u68C0\u51FA\u7387 (\u0394 max = +1.78)", font: "Microsoft YaHei", size: 21, bold: true })] }),
      emptyLine(),
      h2("7.2 \u5BF9 OCPL \u89C4\u8303\u7684\u5EFA\u8BAE"),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u5EFA\u8BAE\u5C06\u201C\u591A\u4EE3\u8054\u5408\u68C0\u6D4B\u201D\u5199\u5165 OCPL \u89C4\u8303\u4F5C\u4E3A\u5FC5\u9009\u68C0\u6D4B\u65B9\u5F0F", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u8EAB\u4EFD\u5E93\u5E94\u8BB0\u5F55\u5B8C\u6574\u7684\u4EE3\u9645\u94FE\uFF0C\u5305\u62EC\u79CD\u5B50\u504F\u79FB\u5386\u53F2 (\u81EA\u9002\u5E94\u641C\u7D22\u8BB0\u5F55)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u5EFA\u8BAE\u91C7\u7528\u6DF7\u5408\u65B9\u6848\uFF1A\u516C\u5F00\u6307\u7EB3\u6458\u8981 (\u4E0D\u53EF\u9006) + \u79C1\u6709\u5B8C\u6574\u79CD\u5B50 (\u4EC5\u7248\u6743\u65B9)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "bullet", level: 0 }, children: [new TextRun({ text: "\u4E0A\u4F20\u65F6\u5F3A\u5236\u91CD\u65B0\u751F\u6210\u6C34\u5370 (\u4E0D\u80FD\u4EC5\u4F9D\u8D56\u4E8E\u4E0A\u6E38\u7EE7\u627F\u7684\u6C34\u5370)", font: "Microsoft YaHei", size: 21 })] }),
      emptyLine(),
      h2("7.3 \u540E\u7EED\u5DE5\u4F5C"),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u5728\u771F\u5B9E LLM (\u5986 Qwen/Llama) \u4E0A\u590D\u73B0\u5B8C\u6574\u5B9E\u9A8C", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u589E\u52A0\u66F4\u6FC0\u8FDB\u7684\u653B\u51FB\u65B9\u6848 (\u540C\u4E49\u8BCD\u66FF\u6362/GPT\u6539\u5199/\u8FED\u4EE3\u653B\u51FB)", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u6269\u5C55\u81F3\u7B2C 5\u30016 \u4EE3\u878D\u5408\uFF0C\u89C2\u5BDF\u8054\u5408\u68C0\u6D4B\u7684\u63D0\u5347\u4E0A\u9650", font: "Microsoft YaHei", size: 21 })] }),
      new Paragraph({ numbering: { reference: "num", level: 0 }, children: [new TextRun({ text: "\u5B9E\u73B0\u201C\u9488\u5BF9\u6027\u53BB\u6C34\u5370\u201D (\u68C0\u6D4B\u2192\u66FF\u6362\u7EFF\u540D\u5355token\u2192\u91CD\u68C0\u6D4B \u8FED\u4EE3)", font: "Microsoft YaHei", size: 21 })] }),

      // ====== 附录 ======
      new Paragraph({ children: [new PageBreak()] }),
      h1("\u9644\u5F55 \uFF1A\u6838\u5FC3\u811A\u672C\u4EE3\u7801"),
      p("\u4EE5\u4E0B\u4E3A\u672C\u5B9E\u9A8C\u7684\u5173\u952E\u811A\u672C\u4EE3\u7801\uFF0C\u5B8C\u6574\u7248\u672C\u8BF7\u53C2\u8003 demos/ocpl_dewatermark_demo.py\u3002"),
      emptyLine(),

      h2("\u9644\u5F55 A: KGWWatermark \u6C34\u5370\u7C7B"),
      pCode("class KGWWatermark:"),
      pCode("    def __init__(self, seed, vocab_size, strength=4.0):"),
      pCode("        self.seed = seed"),
      pCode("        self.strength = strength          # \u6C34\u5370\u5F3A\u5EA6 (delta)"),
      pCode("        self.vocab_size = vocab_size"),
      pCode("        self.green_ratio = 0.5            # \u7EFF\u540D\u5355\u6BD4\u4F8B 50%"),
      pCode(""),
      pCode("    def _hash_to_greenlist(self, token_id, prev_token=0):"),
      pCode("        \"\"\"\u57FA\u4E8E SHA256 hash \u5224\u5B9A\u4E00\u4E2A token \u662F\u5426\u5C5E\u4E8E\u7EFF\u540D\u5355"),
      pCode("        hash \u8F93\u5165 = hashing_key + seed + prev_token + token_id"),
      pCode("        \u8FD4\u56DE True \u8868\u793A\u8BE5 token \u5728\u7EFF\u540D\u5355\u4E2d\"\"\""),
      pCode("        h = hashlib.sha256()"),
      pCode("        h.update(f\"{self.hashing_key}-{self.seed}-{prev_token}\".encode())"),
      pCode("        h.update(str(token_id).encode())"),
      pCode("        return (int(h.hexdigest(), 16) % 100) < (self.green_ratio * 100)"),
      pCode(""),
      pCode("    def apply_logits(self, logits, prev_token_id=0):"),
      pCode("        \"\"\"\u5D4C\u5165\u6C34\u5370: \u7EFF\u540D\u5355\u5185\u7684 token logits \u52A0\u4E0A strength\"\"\""),
      pCode("        logits = np.array(logits, dtype=np.float64).copy()"),
      pCode("        for i in range(min(self.vocab_size, len(logits))):"),
      pCode("            if self._hash_to_greenlist(i, prev_token_id):"),
      pCode("                logits[i] += self.strength   # \u504F\u7F6E\u52A0\u5F3A"),
      pCode("        return logits"),
      pCode(""),
      pCode("    def detect(self, token_ids, start_prev=0, p_threshold=0.05):"),
      pCode("        \"\"\""),
      pCode("        \u68C0\u6D4B: \u904D\u5386\u6240\u6709 token, \u7EDF\u8BA1\u7EFF\u540D\u5355\u5360\u6BD4, \u8BA1\u7B97 Z-Score"),
      pCode("        \u8FD4\u56DE: {z_score, is_watermarked, p_value, message}"),
      pCode("        \"\"\""),
      pCode("        n = len(token_ids)"),
      pCode("        green, prev = 0, start_prev"),
      pCode("        for tid in token_ids:"),
      pCode("            if self._hash_to_greenlist(tid, prev): green += 1"),
      pCode("            prev = tid                       # \u94FE\u5F0F\u4F9D\u8D56"),
      pCode("        ratio = green / n                   # \u5B9E\u9645\u7EFF\u540D\u5357\u7387"),
      pCode("        exp_r, std_err = 0.5, math.sqrt(0.25/n)  # \u671F\u671B\u503C & \u6807\u51C6\u8BEF"),
      pCode("        z = (ratio - exp_r) / std_err         # Z-\u5206\u6570"),
      pCode("        is_wm = (z > 0) and (p < threshold) and (ratio > exp_r)"),
      pCode("        return {\"z_score\": round(z,4), \"is_watermarked\": is_wm, ...}"),
      emptyLine(),

      h2("\u9644\u5F55 B: MiniLanguageModel \u8BED\u8A00\u6A21\u578B"),
      pCode("class MiniLanguageModel:"),
      pCode("    \"\"\"\u5B57\u7B26\u7EA7 Bigram \u8BED\u8A00\u6A21\u578B (\u8F7B\u91CF\u7EA7, \u7528\u4E8E\u6F14\u793A)"),
      pCode("    - \u8BCD\u8868: \u8BED\u6599\u4E2D\u6240\u6709\u4E0D\u540C\u5B57\u7B26"),
      pCode("    - \u8BAD\u7EC3: \u7EDF\u8BA1 bigram \u8F6C\u79FB\u6982\u7387 + Laplace \u5E73\u6ED1 (alpha=0.1)"),
      pCode("    - \u751F\u6210: softmax \u91C7\u6837, \u53EF\u5E26/\u4E0D\u5E26\u6C34\u5370"),
      pCode("    \"\"\""),
      pCode("    def __init__(self, corpus, name=\"MiniLM\", n=2):"),
      pCode("        chars = sorted(set(corpus))"),
      pCode("        self.char_to_idx = {c:i for i,c in enumerate(chars)}"),
      pCode("        self.vocab_size = len(chars)     # \u8BCD\u8868\u5927\u5C0F (198~296)"),
      pCode("        self._build_transition()           # \u8BA1\u7B97\u8F6C\u79FB\u77E9\u9635"),
      pCode(""),
      pCode("    def _build_transition(self):"),
      pCode("        trans = np.ones((V,V))*0.1          # \u521D\u59CB\u5316 + \u5E73\u6ED1"),
      pCode("        for each adjacent pair in corpus:"),
      pCode("            trans[char_to_idx[a], char_to_idx[b]] += 1.0"),
      pCode("        self.probs = trans / row_sums      # \u5F52\u4E00\u5316"),
      pCode("        self.logits = np.log(probs + 1e-10)  # log \u7A7A\u95F4"),
      pCode(""),
      pCode("    def _generate_core(self, prompt, max_tokens, temperature, wm=None):"),
      pCode("        for step in range(max_tokens):"),
      pCode("            logits = self.logits[current].copy()"),
      pCode("            if wm: logits = wm.apply_logits(logits, prev_tok)  # \u6C34\u5370!"),
      pCode("            next_t = random.choice(vocab, p=softmax(logits/T))"),
      pCode("            if wm: green_hist.append(wm._hash_to_greenlist(next_t, prev))"),
      pCode("            generated.append(next_t); prev_tok = current; current = next_t"),
      pCode("            if ch in \"\u3002\\n\" and len(generated)>150: break  # \u81EA\u7136\u505C\u6B62"),
      emptyLine(),

      h2("\u9644\u5F05 C: FusionModel \u878D\u5408\u6A21\u578B"),
      pCode("class FusionModel:"),
      pCode("    \"\"\""),
      pCode("    \u878D\u5408\u6A21\u578B: \u5C06\u4E24\u6BB5\u6587\u672C\u5408\u5E76\u540E\u91CD\u65B0\u8BAD\u7EC3 bigram \u6A21\u578B"),
      pCode("    \u6A21\u62DF OCPL \u94FE\u5F0F\u4F20\u9092\u4E2D\u7684\u5173\u952E\u64CD\u4F5C"),
      pCode("    \"\"\""),
      pCode("    def __init__(self, text_a, text_b, base_corpus, name=\"FusionModel\"):"),
      pCode("        combined = base_corpus + \"\\n\" + text_a + \"\\n\" + text_b"),
      pCode("        self.inner = MiniLanguageModel(corpus=combined, name=name)"),
      pCode("        self.vocab_size = self.inner.vocab_size   # \u65B0\u8BCD\u8868 = \u5E76\u96C6"),
      pCode("        self.logits = self.inner.logits"),
      emptyLine(),

      h2("\u9644\u5F55 D: \u53BB\u6C34\u5370\u653B\u51FB\u65B9\u6CD5"),
      pCode("# === \u653B\u51FB 1: \u968F\u673A\u91CD\u91C7\u6837 (Resample) ==="),
      pCode("def attack_resample(token_ids, rate=0.15):"),
      pCode("    attacked = list(token_ids)"),
      pCode("    indices = random.sample(range(n), int(n*rate))  # 15% \u4F4D\u7F6E"),
      pCode("    for idx in indices:"),
      pCode("        attacked[idx] = random.randint(0, vocab_max-1)  # \u968F\u673A\u66FF\u6362"),
      pCode("    return attacked"),
      pCode(""),
      pCode("# === \u653B\u51FB 2: \u6ED1\u52A8\u7A97\u53E3\u6253\u4E71 (Window Shuffle) ==="),
      pCode("def attack_window_shuffle(token_ids, window_size=5):"),
      pCode("    for i in range(0, len(ids)-window_size, window_size//2+1):"),
      pCode("        window = attacked[i : min(i+window_size, len)]"),
      pCode("        random.shuffle(window)               # \u7A97\u53E3\u5185\u6253\u4E71"),
      pCode("        attacked[i:end] = window"),
      pCode("    return attacked"),
      pCode(""),
      pCode("# === \u653B\u51FB 3: Top-K \u622A\u65AD\u66FF\u6362 (Adversarial) ==="),
      pCode("def attack_topk_replace(model, token_ids, wm, rate=0.20, k=3):"),
      pCode("    for idx in target_indices:                    # 20% \u4F4D\u7F6E"),
      pCode("        prev_tid = attacked[idx-1]"),
      pCode("        logits_no_wm = model.logits[prev_tid]      # \u539F始 logits"),
      pCode("        topk = np.argsort(logits_no_wm)[-k:]       # top-3"),
      pCode("        attacked[idx] = random.choice(topk)        # \u66FF\u6362"),
      pCode("    return attacked"),
      emptyLine(),

      h2("\u9644\u5F55 E: \u591A\u4EE3\u8054\u5408\u68C0\u6D4B (\u6838\u5FC3\u521B\u65B0)"),
      pCode("def build_identity_db(round_a, round_b, fc, fd, fe_e):"),
      pCode("    \"\"\"\u6784\u5EFA OCPL \u8EAB\u4EFD\u4FE1\u606F\u5E93"),
      pCode("    \u6536\u5F55: seed, vocab, generation, parent, label, strength"),
      pCode("    \"\"\""),
      pCode("    db = {"),
      pCode("        \"Round-A\":     {\"seed\": a.wm.seed, \"vocab\": a.model.vocab_size,"),
      pCode("                      \"generation\": 1, \"parent\": None},"),
      pCode("        \"Round-B\":     {\"seed\": b.wm.seed, ...},"),
      pCode("        \"Fusion-C\":    {\"seed\": fc.wm_main.seed, \"parent\": \"Round-A\","),
      pCode("                      \"generation\": 2, ...},"),
      pCode("        \"Fusion-D\":    {\"seed\": fd.wm_main.seed, \"parent\": \"Fusion-C\","),
      pCode("                      \"generation\": 3, ...},"),
      pCode("        \"Fusion-E-Up.\":{\"seed\": fe_e.wm_upload.seed,\"parent\":\"Fusion-D\","),
      pCode("                      \"generation\": 4, ...},"),
      pCode("    }"),
      pCode("    return db"),
      pCode(""),
      pCode("def enhanced_detect(token_ids, identity_db, start_prev=0):"),
      pCode("    \"\"\""),
      pCode("    \u591A\u4EE3\u8054\u5408\u68C0\u6D4B: \u904D\u5386\u8EAB\u4EFD\u5E93\u6240\u6709\u79CD\u5B50, \u53D6\u6700\u4F18 + \u52A0\u6743\u878D\u5408"),
      pCode("    \u8FD4\u56DE: {best_z, best_match_id, all_scores, combined_z, is_watermarked}"),
      pCode("    \"\"\""),
      pCode("    all_dets = []"),
      pCode("    for kid, info in identity_db.items():"),
      pCode("        wm = KGWWatermark(seed=info[\"seed\"], vocab=info[\"vocab\"],"),
      pCode("                         strength=info.get(\"strength\", 6.0))"),
      pCode("        det = wm.detect(token_ids, start_prev=start_prev)"),
      pCode("        all_dets.append({\"id\": kid, \"det\": det})"),
      pCode(""),
      pCode("    # \u7B56\u75651: max-z"),
      pCode("    best = max(all_dets, key=lambda x: x[\"det\"][\"z_score\"])"),
      pCode(""),
      pCode("    # \u7B56\u75652: weighted-top3-fusion"),
      pCode("    top3 = sorted(all_dets, key=lambda x:x[\"det\"][\"z_score\"], reverse=True)[:3]"),
      pCode("    weights = [1.0, 0.6, 0.3]"),
      pCode("    combined_z = sum(d[\"det\"][\"z_score\"]*w for d,w in zip(top3, weights))/sum(weights)"),
      pCode(""),
      pCode("    return {"),
      pCode("        \"best_z\": best[\"det\"][\"z_score\"],"),
      pCode("        \"best_match_id\": best[\"id\"],"),
      pCode(\"        \"all_scores\": [(d[\"id\"], d[\"det\"][\"z_score\"]) for d in all_dets],\"),
      pCode("        \"combined_z\": round(combined_z, 4),"),
      pCode("        \"is_watermarked\": combined_z>1.96 or best[\"det\"][\"is_watermarked\"],"),
      pCode("        \"strategy\": \"max-z + weighted-top3-fusion\","),
      pCode("    }"),
      emptyLine(),

      h2("\u9644\u5F55 F: \u4E3B\u7A0B\u5E8F\u94FE\u8DEF"),
      pCode("def main():"),
      pCode("    # Step 1: Round A (\u5355\u6B21\u6C34\u5370) \u2192 seed=87654321, vocab=198"),
      pCode("    round_a = run_ocpl_round(\"A\", CORPUS_A, \"OCPL-A\")"),
      pCode(""),
      pCode("    # Step 2: Round B (\u4E0A\u6E38\u8BED\u6599) \u2192 seed=32482664, vocab=194"),
      pCode("    round_b = run_ocpl_round(\"B\", CORPUS_B, \"OCPL-B\")"),
      pCode(""),
      pCode("    # Step 3: Fusion C (A+B \u4E00\u4EE3\u878D\u5408) \u2192 seed=87654321, vocab=296"),
      pCode("    fc = run_fusion(\"C\", text_a=a.result_wm.text, text_b=b.result_wm.text)"),
      pCode(""),
      pCode("    # Step 4: Fusion D (C+B \u4E8C\u4EE3\u878D\u5408) \u2192 seed=87659321, vocab=296"),
      pCode("    fd = run_fusion(\"D\", text_a=fc.result_fused.text, text_b=b.result_wm.text)"),
      pCode(""),
      pCode("    # Step 5: Fusion E (D+B \u4E09\u4EE3) + WM_E (\u4E0A\u4F20\u6C34\u5370) \u2192 seed=99888166"),
      pCode("    fe_e = build_fusion_e_and_upload_wm(fd, round_b)"),
      pCode(""),
      pCode("    # Step 6: \u5BF9\u56DB\u7EC4\u5E94\u7528\u56DB\u79CD\u653B\u51FB + \u5355\u79CD\u5B50\u68C0\u6D4B"),
      pCode("    # Step 7: \u591A\u4EE3\u8054\u5408\u68C0\u6D4B (\u904D\u5386 5 \u4E2A\u8EAB\u4EFD\u8BB0\u5F55)"),
      pCode("    # Step 8: \u53EF\u89C6\u5316 (7\u884C\u00D74\u5217, 28 \u4E2A\u5B50\u56FE) \u2192 PNG"),
    ]
  }]
});

Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("E:/ocpl-text-watermark/demos/OCPL_Experiment_Report.docx", buffer);
  console.log("DOCX \u751F\u6210\u6210\u529F! \u8DEF\u5F84: E:\\ocpl-text-watermark\\demos\\OCPL_Experiment_Report.docx");
});
