# Multi-node and multi-account design

## Local agent

Every VPS runs the same VPS-Status agent. Each installation has:
- a unique `node_id`;
- an operator-defined display name;
- local collection and local history (history is planned);
- no listening socket and no remote command channel.

This works independently of cloud provider and account. An OCI ARM64 node and an OCI AMD64 node use the same code. Non-OCI Linux nodes can use the local monitoring features too.

## Optional fleet dashboard

A future fleet dashboard may group nodes by:
- operator-defined group (for example Tokyo, US, production, test);
- architecture (ARM64 / AMD64);
- provider;
- cloud account label;
- region.

A node's local agent must continue working if the fleet dashboard is offline.

## OCI account isolation

OCI account-wide inventory and usage/cost data are separate from local node metrics. Each OCI account uses a separately named read-only credential profile and explicit account label. Never copy one account's private key into another account's configuration.

The future OCI integration should:
- query only explicitly configured compartments and regions;
- use minimum read-only IAM permissions;
- keep API credentials outside Apache's document root and outside the agent's public JSON;
- label every result with the source OCI account;
- distinguish tenant-level usage/cost from per-instance network counters;
- continue showing local metrics when cloud API calls fail.

## Central dashboard security

The central dashboard must be read-only. It may retrieve sanitized snapshots from explicitly configured nodes, but it must not:
- accept arbitrary URLs from dashboard visitors;
- provide remote shell or command execution;
- restart or stop services or containers;
- upload files or edit node configuration;
- proxy arbitrary requests to a node.

If node snapshots are private, use a narrowly scoped authentication mechanism between the hub and each node. Do not place shared secrets in browser JavaScript or public JSON.

## Rollout sequence

1. Validate the local agent on one ARM64 host and one AMD64 host.
2. Stabilize the local JSON schema and upgrade process.
3. Add local history and traffic accounting.
4. Add optional OCI account inventory/usage modules.
5. Design and test the central fleet view after the local agent is stable.
