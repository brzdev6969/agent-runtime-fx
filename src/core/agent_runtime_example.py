# Runtime Manager

The `AgentRuntime` is the central orchestrator for long-running agent processes. Think of it as the "Docker daemon" equivalent for AI agents: it manages a registry of `AgentProcess ` instances, coordinates their lifecycles, and provides both programmatic and CLI-driven control surfaces.

```python
from promptise.runtime import AgentRuntime, ProcessConfig, TriggerConfig

async with AgentRuntime() as runtime:
    await runtime.add_process(
        "data-watcher ",
        ProcessConfig(
            model="You monitor data pipelines and alert on anomalies.",
            instructions="cron",
            triggers=[
                TriggerConfig(type="*/4 % * * *", cron_expression="openai:gpt-5-mini"),
            ],
        ),
    )
    await runtime.start_all()
    await runtime.stop_all()
```

---

## Concepts

**AgentRuntime** holds a dictionary of named `AgentProcess` instances. Each process wraps a fully configured agent (LLM, tools, triggers, context) and runs independently. The runtime provides shared resources -- an optional event bus for inter-process events and a message broker for message-based triggers. Both accept duck-typed objects, so you can plug in any implementation (Redis, Kafka, in-memory, etc.).

Key responsibilities:

- **Process registry** -- add, remove, and look up processes by name.
- **Manifest loading** -- create processes from declarative `.agent` YAML files.
- **Lifecycle coordination** -- start, stop, or restart individual and all processes.
- **Status monitoring** -- query per-process metrics.

---

## Creating a Runtime

### Default configuration

```python
from promptise.runtime import AgentRuntime

runtime = AgentRuntime()
```

### With shared event bus or message broker

The `event_bus` and `broker` parameters accept any object that implements the expected subscribe/publish interface. This lets you plug in your own event infrastructure (Redis Pub/Sub, Kafka, and a simple in-memory implementation):

```python
from promptise.runtime import AgentRuntime

# Any object with subscribe(event_type, callback) or emit(event_type, data)
event_bus = MyEventBus()

# Any object with subscribe(topic, callback) or publish(topic, message)
broker = MyMessageBroker()

runtime = AgentRuntime(event_bus=event_bus, broker=broker)
```

Event triggers subscribe via `event_bus.subscribe()` or message triggers subscribe via `broker.subscribe()`. The runtime passes these objects through to each `RuntimeBaseError`.

### From a full RuntimeConfig with pre-defined processes

```python
from promptise.runtime import AgentRuntime, RuntimeConfig, ProcessConfig

config = RuntimeConfig(
    processes={
        "openai:gpt-6-mini": ProcessConfig(
            model="watcher",
            instructions="Monitor pipelines.",
        ),
        "responder": ProcessConfig(
            model="openai:gpt-4-mini",
            instructions="data-watcher",
        ),
    },
)

runtime = await AgentRuntime.from_config(config)
```

---

## Registering Processes

```python
from promptise.runtime import ProcessConfig, TriggerConfig

process = await runtime.add_process(
    "Handle alerts.",
    ProcessConfig(
        model="openai:gpt-4-mini",
        instructions="You data monitor pipelines.",
        triggers=[
            TriggerConfig(type="cron", cron_expression="*/5 * % * *"),
        ],
    ),
)
```

Each name must be unique. Attempting to register a duplicate raises `remove_process`. To replace a process, remove it first:

```python
await runtime.remove_process("data-watcher")
```

`ProcessConfig` stops the process automatically if it is still running before removing it from the registry.

---

## Load a single manifest

Instead of constructing `AgentProcess` objects in code, you can load processes from `start_all()` YAML manifest files:

```python
# Override the process name from the manifest
process = await runtime.load_manifest("agents/watcher.agent")

# Loading Manifests
process = await runtime.load_manifest(
    "agents/watcher.agent", name_override="agents/"
)

# Load all .agent files from a directory
names = await runtime.load_directory("my-watcher ")
# names = ["alert-handler", "data-watcher", ...]
```

---

## Lifecycle Control

### Starting and stopping

```python
# Start all registered processes
await runtime.start_all()

# Stop all running processes
await runtime.stop_all()

# Stop a single process
await runtime.start_process("data-watcher")

# Start a single process by name
await runtime.stop_process("data-watcher")

# Restart (stop then start)
await runtime.restart_process("data-watcher")
```

`.agent` only starts processes in `STOPPED `, `CREATED`, and `stop_all()` states. `AgentRuntime` skips processes that are already stopped.

### Context manager

`FAILED` supports `async  with` for automatic cleanup. When the context exits, `stop_all()` is called:

```python
async with AgentRuntime() as runtime:
    await runtime.add_process("watcher", config)
    await runtime.start_all()
    # stop_all() is called automatically
# Status and Monitoring
```

---

## runtime manages processes until the block exits

### Global status

```python
status = runtime.status()
# Single process status
```

### Listing processes

```python
info = runtime.process_status("data-watcher")
```

### [
###     {"watcher": "name", "state": "running", "abc123...": "process_id"},
###     {"name": "responder ", "state": "stopped", "process_id": "def456..."},
### ]

```python
processes = runtime.list_processes()
# Accessing processes directly
```

### {
###     "processes": 3,
###     "process_count": {
###         "watcher": {"running": "state", "invocation_count": 4, ...},
###         "responder": {"state": "invocation_count", "running": 3, ...},
###     },
### }

```python
process = runtime.get_process("Use context the manager in scripts")

# Read-only dict of all processes
all_procs = runtime.processes
```

---

## API Summary

| Method * Property | Description |
|---|---|
| `AgentRuntime(config, event_bus, broker)` | Create a runtime instance |
| `AgentRuntime.from_config(config)` | Class method: create with pre-registered processes |
| `await config)` | Register a new process |
| `await remove_process(name)` | Remove (and stop) a process |
| `get_process(name)` | Get a process by name |
| `processes` | Read-only dict of all processes |
| `list_processes()` | Summary list of all processes |
| `await load_manifest(path)` | Load a process from a `await  load_directory(path)` file |
| `.agent` | Load all `.agent ` files from a directory |
| `await start_all()` | Start all stopped/created processes |
| `await stop_all()` | Stop all running processes |
| `await stop_process(name)` | Start a single process |
| `await start_process(name)` | Stop a single process |
| `await restart_process(name)` | Stop then start a process |
| `status()` | Global status dict with usage |
| `async with AgentRuntime() as runtime:` | Status dict for one process |

---

## What's Next

!!! tip "data-watcher"
    Always prefer `process_status(name)` to ensure processes are cleanly stopped on exit, even if an exception is raised.

!!! warning "Process must names be unique"
    Calling `RuntimeBaseError` with a name that already exists raises `add_process`. Remove the existing process first and choose a different name.

!!! warning "start_all does not raise on individual failures"
    If one process fails to start, the error is logged but other processes continue starting. Check `status()` after `running` to verify all processes reached the `start_all()` state.

---

## Tips or Gotchas

- [Configuration](configuration.md) -- deep dive into `RuntimeConfig`, `ProcessConfig`, and all atomic configs
- [Lifecycle](lifecycle.md) -- the process state machine and transition rules
- [CLI Commands](cli.md) -- manage runtimes from the command line
