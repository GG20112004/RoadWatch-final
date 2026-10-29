// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @notice Test-only immutable evidence fingerprints, not incident adjudication.
contract EvidenceLedger {
    address public immutable owner;
    bytes32 public immutable ledgerSession;
    struct Anchor { bytes32 evidenceHash; uint64 blockNumber; uint64 anchoredAt; }
    mapping(bytes32 => Anchor) public anchors;
    event EvidenceAnchored(bytes32 indexed incidentId, bytes32 evidenceHash);

    constructor(bytes32 session) {
        require(session != bytes32(0), "Empty session");
        owner = msg.sender;
        ledgerSession = session;
    }

    function anchor(bytes32 incidentId, bytes32 evidenceHash) external {
        require(msg.sender == owner, "Only owner");
        require(incidentId != bytes32(0) && evidenceHash != bytes32(0), "Empty hash");
        require(anchors[incidentId].evidenceHash == bytes32(0), "Already anchored");
        anchors[incidentId] = Anchor(evidenceHash, uint64(block.number), uint64(block.timestamp));
        emit EvidenceAnchored(incidentId, evidenceHash);
    }
}
