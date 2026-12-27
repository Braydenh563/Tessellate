// A document out to Word and back in the running app, in two styles, then a file in Word's own shape (tests/test_word_fields.py).
const fs = require("fs");
const { boot } = require(process.env.SWEEPS + "/lib.js");
(async () => {
  const { browser, page } = await boot();
  const errors = [];
  page.on("pageerror", (error) => errors.push(String(error).slice(0, 300)));
  await page.evaluate(async () => {
    switchTab("documents");
    await ensureModule("library");
    await ensureModule("printer");
    await lazyScript("/js/documents-word.js");
    window.sent = (blob) => blob.arrayBuffer().then((buffer) => btoa(new Uint8Array(buffer).reduce((all, one) => all + String.fromCharCode(one), "")));
  });
  const out = { errors, back: {}, files: {} };
  const essay = fs.readFileSync(process.env.ESSAY, "utf8");
  //: An added footnote style and an added numbered one, each kept in the notebook as the picker keeps it.
  for (const name of ["footnote", "ieee"]) {
    out[name] = await page.evaluate(async (csl) => (await apiJson("/citation-styles", { method: "POST", body: JSON.stringify({ csl }) })).slug, fs.readFileSync(`${process.env.CSL}/${name}.csl`, "utf8"));
  }
  await page.evaluate(() => lazyScript("/js/documents-cite-styles.js").then(() => docCiteStyles.load(true)));
  for (const style of ["apa", "numbers", "footnote", "ieee"]) {
    const text = essay.replace("citations: apa\n", style === "numbers" ? "" : `citations: ${out[style] || style}\n`);
    if (out[style]) await page.evaluate((slug) => docCiteStyles.want(slug), out[style]);
    out.files[style] = await page.evaluate(async (content) => {
      const made = await apiJson("/documents", { method: "POST", body: JSON.stringify({ title: "Essay", content, file_type: "md" }) });
      await loadDocuments(made.id);
      await new Promise((done) => setTimeout(done, 900));
      const real = window.saveFile;
      let kept = null;
      window.saveFile = async (_name, blob) => void (kept = blob);
      await docWordExport(printPages.read());
      window.saveFile = real;
      return sent(kept);
    }, text);
  }
  const read = (data) => page.evaluate(async (packed) => {
    const got = await docWordImport(new File([Uint8Array.from(atob(packed), (c) => c.charCodeAt(0))], "back.docx"));
    if (!got.upload) return got.content;
    const form = new FormData();
    form.append("file", got.upload);
    return (await apiJson("/documents/import", { method: "POST", headers: authHeaders(), body: form })).content;
  }, data);
  for (const [name, data] of Object.entries(out.files)) out.back[name] = await read(data);
  for (const name of ["word", "tracked"]) out.back[name] = await read(fs.readFileSync(process.env[name.toUpperCase()]).toString("base64"));
  console.log(JSON.stringify(out));
  await browser.close();
})();
