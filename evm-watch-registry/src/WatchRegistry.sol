// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @title WatchRegistry
/// @notice EVM port of the Anchor watch-registry program in this repo (solana-watch-registry/).
///         Each authority owns one registry of watched addresses. Mirrors the Anchor rules:
///         only the authority can add/remove/pause, a paused registry rejects adds, and a target
///         can be watched at most once per registry (the Anchor version enforces this with a PDA).
///         Stores public addresses only; holds no funds.
contract WatchRegistry {
    struct Registry {
        bool exists;
        bool paused;
        uint32 count;
    }

    struct WatchEntry {
        bool exists;
        uint64 minAmount; // smallest transfer worth alerting on (token base units)
        address tokenFilter; // address(0) = any token
    }

    mapping(address authority => Registry) public registries;
    mapping(address authority => mapping(address target => WatchEntry)) public entries;

    event RegistryInitialized(address indexed authority);
    event WatchAdded(address indexed authority, address indexed target, uint64 minAmount, address tokenFilter);
    event WatchRemoved(address indexed authority, address indexed target);
    event PausedSet(address indexed authority, bool paused);

    error RegistryExists();
    error NoRegistry();
    error Paused();
    error AlreadyWatched();
    error NotWatched();
    error ZeroTarget();

    function initRegistry() external {
        if (registries[msg.sender].exists) revert RegistryExists();
        registries[msg.sender] = Registry({exists: true, paused: false, count: 0});
        emit RegistryInitialized(msg.sender);
    }

    function addWatch(address target, uint64 minAmount, address tokenFilter) external {
        Registry storage r = registries[msg.sender];
        if (!r.exists) revert NoRegistry();
        if (r.paused) revert Paused();
        if (target == address(0)) revert ZeroTarget();
        WatchEntry storage e = entries[msg.sender][target];
        if (e.exists) revert AlreadyWatched();
        entries[msg.sender][target] = WatchEntry({exists: true, minAmount: minAmount, tokenFilter: tokenFilter});
        unchecked {
            r.count += 1;
        }
        emit WatchAdded(msg.sender, target, minAmount, tokenFilter);
    }

    function removeWatch(address target) external {
        Registry storage r = registries[msg.sender];
        if (!r.exists) revert NoRegistry();
        if (!entries[msg.sender][target].exists) revert NotWatched();
        delete entries[msg.sender][target];
        unchecked {
            r.count -= 1;
        }
        emit WatchRemoved(msg.sender, target);
    }

    function setPaused(bool paused) external {
        Registry storage r = registries[msg.sender];
        if (!r.exists) revert NoRegistry();
        r.paused = paused;
        emit PausedSet(msg.sender, paused);
    }

    function isWatched(address authority, address target) external view returns (bool) {
        return entries[authority][target].exists;
    }
}
