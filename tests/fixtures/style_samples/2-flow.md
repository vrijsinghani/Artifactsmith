# How a publish request moves

A publish request is checked, built, then stored. A failed check stops it before anything is written.

```mermaid
flowchart TD
    A["Agent sends content"] --> B{"Passes safety checks?"}
    B -->|"Yes"| C["Render page"]
    B -->|"No"| D["Return the reason"]
    C --> E["Store file"]
    E --> F["Return share link"]
```

## Who talks to whom

```mermaid
sequenceDiagram
    participant U as Agent
    participant S as Server
    participant R as Storage
    U->>S: publish(content)
    S->>R: write file
    R-->>S: ok
    S-->>U: share link
```

## Timing

Each step is short. Rendering takes most of the time on large tables.
