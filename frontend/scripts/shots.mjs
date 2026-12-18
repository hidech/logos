// Capturas de la app con Playwright (Chromium headless). Uso:
//   node frontend/scripts/shots.mjs <id_con_analisis> [clip_para_subir]
import { chromium } from "playwright";
import { existsSync, mkdirSync, readdirSync } from "node:fs";
import { homedir } from "node:os";

const BASE = process.env.LOGOS_URL ?? "http://127.0.0.1:5181";
const OUT = new URL("../../docs/capturas/", import.meta.url).pathname;
mkdirSync(OUT, { recursive: true });
const [id, clip] = process.argv.slice(2);
// Reusar el Chromium ya descargado en la caché (evita bajar otro de ~150 MB si la versión no calza)
function cachedShell() {
  if (process.env.PW_CHROMIUM) return process.env.PW_CHROMIUM;
  const dir = homedir() + "/Library/Caches/ms-playwright";
  if (!existsSync(dir)) return undefined;
  const v = readdirSync(dir).filter((d) => d.startsWith("chromium_headless_shell-")).sort().pop();
  const exe = v && `${dir}/${v}/chrome-headless-shell-mac-arm64/chrome-headless-shell`;
  return exe && existsSync(exe) ? exe : undefined;
}
const browser = await chromium.launch({ executablePath: cachedShell() });
const shot = async (page, name) => { await page.waitForTimeout(400); await page.screenshot({ path: OUT + name + ".png" }); console.log("captura", name); };

async function desktop() {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await page.goto(BASE + "/#/");
  await page.waitForSelector("text=Library");
  await page.waitForTimeout(1200);
  await shot(page, "01-biblioteca");
  if (clip) {
    await page.setInputFiles('input[type="file"]', clip);
    await page.getByRole("radio", { name: /Example/ }).click();
    await shot(page, "02-subir");
    await page.getByRole("button", { name: /^Analyze/ }).click();
    await page.waitForURL(/#\/v\//);
    await page.waitForTimeout(9000);
    await shot(page, "03-progreso");
  }
  await page.goto(BASE + `/#/v/${id}`);
  await page.waitForSelector(".tl");
  await page.waitForTimeout(800);
  // ir a la primera posible falacia
  const fal = page.locator(".pin.fal").first();
  if (await fal.count()) await fal.click(); else await page.keyboard.press("]");
  await page.waitForTimeout(800);
  await shot(page, "04-analisis");
  // reproducción: espacio debe avanzar el tiempo y mover la intervención resaltada
  await page.locator("body").click({ position: { x: 5, y: 5 } }).catch(() => {});
  const t0 = await page.evaluate(() => document.querySelector("video").currentTime);
  await page.keyboard.press(" ");
  await page.waitForTimeout(2500);
  const t1 = await page.evaluate(() => document.querySelector("video").currentTime);
  await page.keyboard.press(" ");
  const now = await page.locator(".utt.now").count();
  console.log(`reproducción: ${t0.toFixed(2)} s -> ${t1.toFixed(2)} s · intervención resaltada: ${now}`);
  if (!(t1 > t0 + 1)) console.log("FALLA: el espacio no reprodujo el video");
  await page.getByRole("tab", { name: /^Findings/ }).click();
  await page.getByRole("button", { name: /^Questions ·/ }).click();
  await shot(page, "05-preguntas");
  await page.getByRole("tab", { name: /^Measured/ }).click();
  await shot(page, "06-medido");
  await page.getByRole("tab", { name: /^Summary/ }).click();
  await shot(page, "07-resumen");
  await page.keyboard.press("?");
  await shot(page, "08-atajos");
  await page.keyboard.press("Escape");
  await page.goto(BASE + "/#/settings");
  await page.waitForSelector("text=AI providers");
  await page.waitForTimeout(800);
  await shot(page, "09-ajustes");
  await page.close();
}

async function small(name, w, h) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2, isMobile: w < 800, hasTouch: w < 800 });
  await page.goto(BASE + `/#/v/${id}`);
  await page.waitForSelector(".tl, .mtabs"); // the phone layout has tabs instead of the timeline
  await page.waitForTimeout(800);
  const fal = page.locator(".pin.fal").first();
  if (await fal.count()) await fal.click();
  await page.waitForTimeout(600);
  await shot(page, `${name}-analisis`);
  await page.screenshot({ path: OUT + `${name}-analisis-completo.png`, fullPage: true });
  await page.goto(BASE + "/#/");
  await page.waitForTimeout(1200);
  await shot(page, `${name}-biblioteca`);
  await page.close();
}

await desktop();
await small("10-tablet", 1024, 1366);
await small("11-telefono", 390, 844);
await browser.close();
