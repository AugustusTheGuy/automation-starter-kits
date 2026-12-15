// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {WatchRegistry} from "../src/WatchRegistry.sol";

/// Minimal Foundry cheatcode interface, so the tests need no vendored forge-std.
interface Vm {
    function prank(address) external;
    function startPrank(address) external;
    function stopPrank() external;
    function expectRevert(bytes4) external;
    function expectEmit(bool, bool, bool, bool) external;
}

contract WatchRegistryTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    WatchRegistry reg;
    address constant ALICE = address(0xA11CE);
    address constant BOB = address(0xB0B);
    address constant T1 = address(0x1111);
    address constant T2 = address(0x2222);

    event WatchAdded(address indexed authority, address indexed target, uint64 minAmount, address tokenFilter);

    function setUp() public {
        reg = new WatchRegistry();
        vm.prank(ALICE);
        reg.initRegistry();
    }

    function test_InitAndAdd() public {
        vm.expectEmit(true, true, false, true);
        emit WatchAdded(ALICE, T1, 1_000, address(0));
        vm.prank(ALICE);
        reg.addWatch(T1, 1_000, address(0));
        require(reg.isWatched(ALICE, T1), "not watched");
        (bool exists, uint64 minAmount, address token) = reg.entries(ALICE, T1);
        require(exists && minAmount == 1_000 && token == address(0), "entry fields");
        (,, uint32 count) = reg.registries(ALICE);
        require(count == 1, "count");
    }

    function test_DoubleInitRejected() public {
        vm.expectRevert(WatchRegistry.RegistryExists.selector);
        vm.prank(ALICE);
        reg.initRegistry();
    }

    function test_SecondSignerCannotWriteFirstRegistry() public {
        // Bob has no registry: his add fails, and Alice's registry is untouched.
        vm.expectRevert(WatchRegistry.NoRegistry.selector);
        vm.prank(BOB);
        reg.addWatch(T1, 1, address(0));
        require(!reg.isWatched(ALICE, T1), "alice registry modified");
        // Bob's own registry is separate from Alice's.
        vm.startPrank(BOB);
        reg.initRegistry();
        reg.addWatch(T1, 1, address(0));
        vm.stopPrank();
        require(reg.isWatched(BOB, T1) && !reg.isWatched(ALICE, T1), "registries not isolated");
    }

    function test_DuplicateRejected() public {
        vm.startPrank(ALICE);
        reg.addWatch(T1, 1, address(0));
        vm.expectRevert(WatchRegistry.AlreadyWatched.selector);
        reg.addWatch(T1, 2, address(0));
        vm.stopPrank();
    }

    function test_PauseBlocksAddsAndUnpauseRestores() public {
        vm.startPrank(ALICE);
        reg.setPaused(true);
        vm.expectRevert(WatchRegistry.Paused.selector);
        reg.addWatch(T1, 1, address(0));
        reg.setPaused(false);
        reg.addWatch(T1, 1, address(0));
        vm.stopPrank();
        require(reg.isWatched(ALICE, T1), "unpause did not restore");
    }

    function test_RemoveWatchAndReAdd() public {
        vm.startPrank(ALICE);
        reg.addWatch(T1, 1, address(0));
        reg.addWatch(T2, 1, address(0));
        reg.removeWatch(T1);
        vm.expectRevert(WatchRegistry.NotWatched.selector);
        reg.removeWatch(T1);
        reg.addWatch(T1, 5, address(0));
        vm.stopPrank();
        (,, uint32 count) = reg.registries(ALICE);
        require(count == 2, "count after remove/re-add");
    }

    function test_ZeroTargetRejected() public {
        vm.expectRevert(WatchRegistry.ZeroTarget.selector);
        vm.prank(ALICE);
        reg.addWatch(address(0), 1, address(0));
    }

    /// Fuzz: any non-zero target can be added exactly once.
    function testFuzz_AddOnce(address target, uint64 minAmount) public {
        if (target == address(0)) return;
        vm.startPrank(ALICE);
        reg.addWatch(target, minAmount, address(0));
        vm.expectRevert(WatchRegistry.AlreadyWatched.selector);
        reg.addWatch(target, minAmount, address(0));
        vm.stopPrank();
    }
}
