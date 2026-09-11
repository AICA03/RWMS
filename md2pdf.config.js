// md-to-pdf 기본 설정 — 한글 폰트·표·이미지 스타일 + A4 여백
module.exports = {
  stylesheet: ["work/pdf.css"],
  pdf_options: {
    format: "A4",
    margin: { top: "18mm", bottom: "18mm", left: "16mm", right: "16mm" },
    printBackground: true,
  },
};
