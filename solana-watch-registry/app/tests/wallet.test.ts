import { Keypair, PublicKey, Transaction } from "@solana/web3.js";
import { describe, expect, it } from "vitest";
import { b58encode, setPausedIx } from "../src/instructions";
import { connectWallet, type WalletWindow } from "../src/wallet";

describe("connectWallet", () => {
  it("hands the wallet a base58 transaction that decodes to the original", async () => {
    const authority = (await Keypair.generate()).publicKey;
    const calls: { method: string; params: { message: string } }[] = [];
    const win: WalletWindow = {
      phantom: {
        solana: {
          connect: async () => ({ publicKey: authority }),
          request: async (call) => calls.push(call),
        },
      },
    };
    const wallet = await connectWallet(win);
    expect(wallet.publicKey).toBe(authority.toBase58());

    const tx = new Transaction({
      feePayer: authority,
      recentBlockhash: PublicKey.default.toBase58() as unknown as Transaction["recentBlockhash"],
    }).add(await setPausedIx(authority, true));
    await wallet.signTransaction(tx);
    expect(calls.map((c) => c.method)).toEqual(["signTransaction"]);
    const wire = await tx.serialize({ requireAllSignatures: false, verifySignatures: false });
    expect(calls[0].params.message).toBe(b58encode(wire));
    const decoded = Transaction.from(wire);
    expect(decoded.feePayer?.equals(authority)).toBe(true);
    expect([...decoded.instructions[0].data].at(-1)).toBe(1);
  });

  it("explains what is missing", async () => {
    await expect(connectWallet({})).rejects.toThrow("not available");
    const solana = { connect: async () => ({}), request: async () => null };
    await expect(connectWallet({ phantom: { solana } })).rejects.toThrow("no public key");
  });
});
