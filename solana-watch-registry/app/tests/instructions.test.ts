import { Keypair, PublicKey, SystemProgram } from "@solana/web3.js";
import { describe, expect, it } from "vitest";
import {
  PROGRAM_ID,
  addWatchIx,
  initRegistryIx,
  parseLamports,
  registryPda,
  removeWatchIx,
  setPausedIx,
  watchPda,
} from "../src/instructions";

const INIT = [131, 22, 4, 103, 24, 94, 163, 239];
const ADD = [46, 204, 2, 157, 62, 4, 247, 72];
const REMOVE = [63, 90, 140, 178, 113, 251, 150, 66];
const PAUSE = [91, 60, 125, 192, 176, 225, 166, 218];

const random = async () => (await Keypair.generate()).publicKey;
const utf8 = new TextEncoder();
const find = async (...seeds: Uint8Array[]) => (await PublicKey.findProgramAddress(seeds, PROGRAM_ID))[0];

describe("instruction builders", async () => {
  const authority = await random();
  const target = await random();
  const registry = await find(utf8.encode("registry"), authority.toBytes());
  const entry = await find(utf8.encode("watch"), registry.toBytes(), target.toBytes());

  it("builds init_registry", async () => {
    const ix = await initRegistryIx(authority);
    expect([...ix.data]).toEqual(INIT);
    expect(ix.programId.equals(PROGRAM_ID)).toBe(true);
    expect(ix.keys.map((k) => k.pubkey.toBase58())).toEqual([
      registry.toBase58(),
      authority.toBase58(),
      SystemProgram.programId.toBase58(),
    ]);
    expect(ix.keys[1].isSigner).toBe(true);
    expect((await registryPda(authority)).equals(registry)).toBe(true);
  });

  it("builds add_watch with min lamports and mint", async () => {
    const mint = await random();
    const min = 2n ** 64n - 1n; // above Number.MAX_SAFE_INTEGER
    const ix = await addWatchIx(authority, target, min, mint);
    const data = Uint8Array.from(ix.data);
    expect(data).toHaveLength(48);
    expect([...data.subarray(0, 8)]).toEqual(ADD);
    expect(new DataView(data.buffer).getBigUint64(8, true)).toBe(min);
    expect(new PublicKey(data.slice(16, 48)).equals(mint)).toBe(true);
    expect(ix.keys.map((k) => k.pubkey.toBase58())).toEqual([
      registry.toBase58(),
      entry.toBase58(),
      authority.toBase58(),
      target.toBase58(),
      SystemProgram.programId.toBase58(),
    ]);
    expect((await watchPda(registry, target)).equals(entry)).toBe(true);
  });

  it("builds remove_watch without the system program", async () => {
    const ix = await removeWatchIx(authority, target);
    expect([...ix.data]).toEqual(REMOVE);
    expect(ix.keys).toHaveLength(3);
    expect(ix.keys.some((k) => k.pubkey.equals(SystemProgram.programId))).toBe(false);
  });

  it("builds set_paused", async () => {
    for (const paused of [true, false]) {
      const ix = await setPausedIx(authority, paused);
      expect([...ix.data]).toEqual([...PAUSE, paused ? 1 : 0]);
      expect(ix.keys.map((k) => k.pubkey.toBase58())).toEqual([registry.toBase58(), authority.toBase58()]);
      expect(ix.keys[1].isSigner).toBe(true);
      expect(ix.keys[1].isWritable).toBe(false);
    }
  });
});

describe("parseLamports", () => {
  it("accepts u64 values only", () => {
    expect(parseLamports(" 1000000 ")).toBe(1_000_000n);
    expect(parseLamports("18446744073709551615")).toBe(2n ** 64n - 1n);
    for (const bad of ["", "-1", "1.5", "1e6", "abc", "18446744073709551616"]) {
      expect(() => parseLamports(bad), bad).toThrow();
    }
  });
});
