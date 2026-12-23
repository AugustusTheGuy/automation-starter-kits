import { expect, test } from "@playwright/test";

type Call = { method: string; params: { message: string } };

const PUB = "Fe2dGytY15xzbqL23RBTT9wCG85CHGtyHCuysiL93uXe";

test("mocked phantom simulates an add and signs only when asked", async ({ page }) => {
  await page.addInitScript((pub) => {
    const key = { toString: () => pub, toBase58: () => pub };
    (window as unknown as { __requests: unknown[] }).__requests = [];
    (window as unknown as { phantom: unknown }).phantom = {
      solana: {
        isPhantom: true,
        publicKey: key,
        connect: async () => ({ publicKey: key }),
        request: async (call: unknown) => {
          (window as unknown as { __requests: unknown[] }).__requests.push(call);
        },
      },
    };
  }, PUB);

  await page.route((url) => url.hostname === "api.devnet.solana.com", async (route) => {
    const body = route.request().postData() || "";
    const payload = body ? (JSON.parse(body) as { id?: number }) : {};
    const id = payload.id ?? 1;
    const json = (result: unknown) =>
      route.fulfill({
        contentType: "application/json",
        body: JSON.stringify({ jsonrpc: "2.0", id, result }),
      });
    if (body.includes("getLatestBlockhash")) {
      return json({
        context: { slot: 1 },
        value: { blockhash: "11111111111111111111111111111111", lastValidBlockHeight: 99 },
      });
    }
    if (body.includes("simulateTransaction")) {
      return json({
        context: { slot: 1 },
        value: { err: null, logs: ["Program log: simulated"], accounts: null, unitsConsumed: 0 },
      });
    }
    return json([]);
  });

  await page.goto("/");
  await expect(page.locator("#sign")).toBeDisabled();
  await page.getByRole("button", { name: "List watches" }).click();
  await expect(page.locator("#watches")).toContainText("Connect Phantom first");
  await page.getByRole("button", { name: "Connect Phantom" }).click();
  await expect(page.locator("#status")).toContainText(PUB);
  await page.locator("#target").fill(PUB);
  await page.getByRole("button", { name: "Simulate add" }).click();
  await expect(page.locator("#sim")).toContainText("err: null");
  await page.getByRole("button", { name: "List watches" }).click();
  await expect(page.locator("#watches")).toContainText("none");

  const requests = () => page.evaluate(() => (window as unknown as { __requests: Call[] }).__requests);
  expect(await requests()).toEqual([]); // nothing is signed until the user presses the button
  await page.getByRole("button", { name: "Sign last simulation" }).click();
  await expect(page.locator("#sim")).toContainText("signed");
  const [call, ...rest] = await requests();
  expect(rest).toEqual([]);
  expect(call.method).toBe("signTransaction");
  expect(call.params.message).toMatch(/^[1-9A-HJ-NP-Za-km-z]{200,}$/);

  await page.locator("#min").fill("1.5");
  await page.getByRole("button", { name: "Simulate add" }).click();
  await expect(page.locator("#sim")).toContainText("whole number");
  await expect(page.locator("#sign")).toBeDisabled();
});
