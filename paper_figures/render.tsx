// Composes panel_a/b/c.png from make_elements.py into one double-column
// journal figure (183 mm = 519 pt wide), with bold panel labels A, B, C.
//
//   npx tsx render.tsx "<test folder>/figures/elements" "<test folder>/figures/figure.pdf"

import fs from "node:fs";
import path from "node:path";
import React from "react";
import { Document, Image, Page, StyleSheet, Text, View, renderToFile } from "@react-pdf/renderer";

const PAGE_WIDTH = 519; // pt, Nature double column
const MARGIN = 7.5;
const IMAGE_WIDTH = PAGE_WIDTH - 2 * MARGIN; // 504 pt = 7.0 in, the width the panels were drawn at
const LABEL_HEIGHT = 14;
const GUTTER = 8;

// PNG width and height live at fixed offsets in the header, so no image library is needed
function pngSize(file: string): { width: number; height: number } {
  const header = fs.readFileSync(file).subarray(0, 24);
  return { width: header.readUInt32BE(16), height: header.readUInt32BE(20) };
}

const styles = StyleSheet.create({
  page: { paddingHorizontal: MARGIN, paddingVertical: MARGIN, backgroundColor: "#ffffff" },
  panel: { marginBottom: GUTTER },
  label: { fontFamily: "Helvetica-Bold", fontSize: 12, height: LABEL_HEIGHT, color: "#000000" },
});

function main() {
  const [elementsDir, outFile] = process.argv.slice(2);
  if (!elementsDir || !outFile) {
    console.error('Usage: npx tsx render.tsx "<elements folder>" "<output.pdf>"');
    process.exit(1);
  }

  const panels = ["a", "b", "c"].map((letter) => {
    const file = path.resolve(elementsDir, `panel_${letter}.png`);
    const { width, height } = pngSize(file);
    // passed as data: react-pdf reads a Windows path like C:\... as a web address and fails to fetch it
    const data = { data: fs.readFileSync(file), format: "png" as const };
    return { letter: letter.toUpperCase(), data, height: (IMAGE_WIDTH * height) / width };
  });

  const pageHeight =
    2 * MARGIN + panels.reduce((sum, p) => sum + LABEL_HEIGHT + p.height, 0) + GUTTER * (panels.length - 1);

  const figure = (
    <Document title={path.basename(outFile, ".pdf")}>
      <Page size={[PAGE_WIDTH, pageHeight]} style={styles.page}>
        {panels.map((p, i) => (
          <View key={p.letter} style={i < panels.length - 1 ? styles.panel : undefined}>
            <Text style={styles.label}>{p.letter}</Text>
            <Image src={p.data} style={{ width: IMAGE_WIDTH, height: p.height }} />
          </View>
        ))}
      </Page>
    </Document>
  );

  renderToFile(figure, path.resolve(outFile)).then(() => {
    console.log(`wrote ${outFile} (${PAGE_WIDTH} x ${pageHeight.toFixed(0)} pt = ${(PAGE_WIDTH / 72 * 25.4).toFixed(0)} x ${(pageHeight / 72 * 25.4).toFixed(0)} mm)`);
  });
}

main();
