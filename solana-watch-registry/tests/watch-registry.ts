import * as anchor from "@anchor-lang/core";
import type { Program } from "@anchor-lang/core";
import assert from "node:assert/strict";
import { describe, it } from "node:test";
import type { WatchRegistry } from "../target/types/watch_registry";

describe("watch-registry", () => {
  const provider = anchor.AnchorProvider.env();
  anchor.setProvider(provider);
  const program = anchor.workspace.WatchRegistry as Program<WatchRegistry>;
  const authority = provider.wallet.publicKey;

  const registryPda = (auth: anchor.web3.PublicKey) =>
    anchor.web3.PublicKey.findProgramAddressSync(
      [Buffer.from("registry"), auth.toBuffer()],
      program.programId,
    );

  const watchPda = (registry: anchor.web3.PublicKey, target: anchor.web3.PublicKey) =>
    anchor.web3.PublicKey.findProgramAddressSync(
      [Buffer.from("watch"), registry.toBuffer(), target.toBuffer()],
      program.programId,
    );

  const accountsForAdd = (
    registry: anchor.web3.PublicKey,
    entry: anchor.web3.PublicKey,
    auth: anchor.web3.PublicKey,
    target: anchor.web3.PublicKey,
  ) => ({
    registry,
    entry,
    authority: auth,
    target,
    systemProgram: anchor.web3.SystemProgram.programId,
  });

  it("inits a registry and adds a watch", async () => {
    const [registry] = registryPda(authority);
    await program.methods
      .initRegistry()
      .accountsPartial({
        registry,
        authority,
        systemProgram: anchor.web3.SystemProgram.programId,
      })
      .rpc();
    const target = anchor.web3.Keypair.generate().publicKey;
    const [entry] = watchPda(registry, target);
    await program.methods
      .addWatch(new anchor.BN(1_000_000), anchor.web3.PublicKey.default)
      .accountsPartial(accountsForAdd(registry, entry, authority, target))
      .rpc();
    const row = await program.account.watchEntry.fetch(entry);
    assert.equal(row.minLamports.toNumber(), 1_000_000);
    assert.equal(row.target.toBase58(), target.toBase58());
  });

  it("rejects a second signer", async () => {
    const [registry] = registryPda(authority);
    const other = anchor.web3.Keypair.generate();
    const sig = await provider.connection.requestAirdrop(other.publicKey, 1_000_000_000);
    await provider.connection.confirmTransaction(sig);
    const target = anchor.web3.Keypair.generate().publicKey;
    const [entry] = watchPda(registry, target);
    await assert.rejects(
      program.methods
        .addWatch(new anchor.BN(1), anchor.web3.PublicKey.default)
        .accountsPartial(accountsForAdd(registry, entry, other.publicKey, target))
        .signers([other])
        .rpc(),
      /ConstraintSeeds|ConstraintHasOne|2006|0x7d6/i,
      "other authority was accepted",
    );
  });

  it("rejects a duplicate watch pda", async () => {
    const [registry] = registryPda(authority);
    const target = anchor.web3.Keypair.generate().publicKey;
    const [entry] = watchPda(registry, target);
    const mint = anchor.web3.PublicKey.default;
    await program.methods
      .addWatch(new anchor.BN(2), mint)
      .accountsPartial(accountsForAdd(registry, entry, authority, target))
      .rpc();
    await assert.rejects(
      program.methods
        .addWatch(new anchor.BN(3), mint)
        .accountsPartial(accountsForAdd(registry, entry, authority, target))
        .rpc(),
      /already in use/i,
      "duplicate pda was accepted",
    );
  });

  it("rejects add while paused, then accepts remove after unpause", async () => {
    const [registry] = registryPda(authority);
    await program.methods.setPaused(true).accountsPartial({ registry, authority }).rpc();
    const blocked = anchor.web3.Keypair.generate().publicKey;
    const [blockedEntry] = watchPda(registry, blocked);
    await assert.rejects(
      program.methods
        .addWatch(new anchor.BN(4), anchor.web3.PublicKey.default)
        .accountsPartial(accountsForAdd(registry, blockedEntry, authority, blocked))
        .rpc(),
      /paused/i,
      "paused add was accepted",
    );
    await program.methods.setPaused(false).accountsPartial({ registry, authority }).rpc();
    const target = anchor.web3.Keypair.generate().publicKey;
    const [entry] = watchPda(registry, target);
    await program.methods
      .addWatch(new anchor.BN(5), anchor.web3.PublicKey.default)
      .accountsPartial(accountsForAdd(registry, entry, authority, target))
      .rpc();
    await program.methods.removeWatch().accountsPartial({ registry, entry, authority }).rpc();
    await assert.rejects(
      program.account.watchEntry.fetch(entry),
      /Account does not exist|not found/i,
      "closed entry still fetched",
    );
  });
});
