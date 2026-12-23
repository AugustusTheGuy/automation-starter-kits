import {
  PublicKey,
  SystemProgram,
  TransactionInstruction,
  type AccountMeta,
} from "@solana/web3.js";

export const PROGRAM_ID = new PublicKey("Cy8SDxDGjFoxsiYvePXq67pdfiLgfJurcqUaTPD557a3");
export const DEVNET_RPC = "https://api.devnet.solana.com";

const INIT = Uint8Array.from([131, 22, 4, 103, 24, 94, 163, 239]);
const ADD = Uint8Array.from([46, 204, 2, 157, 62, 4, 247, 72]);
const REMOVE = Uint8Array.from([63, 90, 140, 178, 113, 251, 150, 66]);
const PAUSE = Uint8Array.from([91, 60, 125, 192, 176, 225, 166, 218]);
export const WATCH_ENTRY_DISC = Uint8Array.from([126, 80, 144, 98, 34, 115, 191, 6]);

const B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

export function b58encode(raw: Uint8Array): string {
  let n = 0n;
  for (const byte of raw) n = n * 256n + BigInt(byte);
  let body = "";
  while (n > 0n) {
    body = B58[Number(n % 58n)] + body;
    n /= 58n;
  }
  let pad = 0;
  for (const byte of raw) {
    if (byte !== 0) break;
    pad += 1;
  }
  return "1".repeat(pad) + body;
}

const utf8 = new TextEncoder();

async function pda(...seeds: Uint8Array[]): Promise<PublicKey> {
  return (await PublicKey.findProgramAddress(seeds, PROGRAM_ID))[0];
}

export function registryPda(authority: PublicKey): Promise<PublicKey> {
  return pda(utf8.encode("registry"), authority.toBytes());
}

export function watchPda(registry: PublicKey, target: PublicKey): Promise<PublicKey> {
  return pda(utf8.encode("watch"), registry.toBytes(), target.toBytes());
}

function build(data: Uint8Array, keys: AccountMeta[]): TransactionInstruction {
  return new TransactionInstruction({ programId: PROGRAM_ID, keys, data });
}

/** Parses a lamport amount as the program stores it: a whole number that fits a u64. */
export function parseLamports(text: string): bigint {
  const digits = text.trim();
  if (!/^\d+$/.test(digits)) throw new Error("Min lamports must be a whole number");
  const value = BigInt(digits);
  if (value > 0xffff_ffff_ffff_ffffn) throw new Error("Min lamports does not fit in 64 bits");
  return value;
}

export async function initRegistryIx(authority: PublicKey): Promise<TransactionInstruction> {
  return build(INIT, [
    { pubkey: await registryPda(authority), isSigner: false, isWritable: true },
    { pubkey: authority, isSigner: true, isWritable: true },
    { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
  ]);
}

export async function addWatchIx(
  authority: PublicKey,
  target: PublicKey,
  minLamports: bigint,
  mint: PublicKey,
): Promise<TransactionInstruction> {
  const data = new Uint8Array(48); // discriminator (8) + min_lamports u64 LE (8) + mint (32)
  data.set(ADD, 0);
  new DataView(data.buffer).setBigUint64(8, minLamports, true);
  data.set(mint.toBytes(), 16);
  const registry = await registryPda(authority);
  return build(data, [
    { pubkey: registry, isSigner: false, isWritable: true },
    { pubkey: await watchPda(registry, target), isSigner: false, isWritable: true },
    { pubkey: authority, isSigner: true, isWritable: true },
    { pubkey: target, isSigner: false, isWritable: false },
    { pubkey: SystemProgram.programId, isSigner: false, isWritable: false },
  ]);
}

export async function removeWatchIx(authority: PublicKey, target: PublicKey): Promise<TransactionInstruction> {
  const registry = await registryPda(authority);
  return build(REMOVE, [
    { pubkey: registry, isSigner: false, isWritable: false },
    { pubkey: await watchPda(registry, target), isSigner: false, isWritable: true },
    { pubkey: authority, isSigner: true, isWritable: true },
  ]);
}

export async function setPausedIx(authority: PublicKey, paused: boolean): Promise<TransactionInstruction> {
  return build(Uint8Array.from([...PAUSE, paused ? 1 : 0]), [
    { pubkey: await registryPda(authority), isSigner: false, isWritable: true },
    { pubkey: authority, isSigner: true, isWritable: false },
  ]);
}

export function targetFromAccountData(data: Uint8Array): string | null {
  if (data.length < 72) return null;
  const disc = data.subarray(0, 8);
  for (let i = 0; i < WATCH_ENTRY_DISC.length; i += 1) {
    if (disc[i] !== WATCH_ENTRY_DISC[i]) return null;
  }
  return new PublicKey(data.subarray(40, 72)).toBase58();
}
