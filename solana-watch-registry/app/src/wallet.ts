import type { Transaction } from "@solana/web3.js";
import { b58encode } from "./instructions";

type Pub = { toString(): string };

/** The part of Phantom's injected Solana provider that this page uses. */
type Injected = {
  connect: () => Promise<{ publicKey?: Pub }>;
  publicKey?: Pub;
  request: (call: { method: "signTransaction"; params: { message: string } }) => Promise<unknown>;
};

export type WalletWindow = { phantom?: { solana?: Injected } };

export type Connected = {
  publicKey: string;
  signTransaction: (tx: Transaction) => Promise<unknown>;
};

/**
 * Connects to window.phantom.solana. Transactions are handed over as base58 bytes through
 * request(), so the wallet never depends on which version of web3.js this page bundles.
 */
export async function connectWallet(win: WalletWindow): Promise<Connected> {
  const injected = win.phantom?.solana;
  if (!injected?.connect) throw new Error("Phantom is not available");
  const res = await injected.connect();
  const key = res?.publicKey?.toString() ?? injected.publicKey?.toString();
  if (!key) throw new Error("Phantom returned no public key");
  return {
    publicKey: key,
    signTransaction: async (tx) => {
      const bytes = await tx.serialize({ requireAllSignatures: false, verifySignatures: false });
      return injected.request({ method: "signTransaction", params: { message: b58encode(bytes) } });
    },
  };
}
