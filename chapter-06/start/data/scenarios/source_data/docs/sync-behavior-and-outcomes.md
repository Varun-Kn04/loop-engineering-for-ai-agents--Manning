# Sync behavior and outcomes

## independent-record-outcomes Independent record outcomes

DataBridge processes records independently. A rejected record does not prevent other valid records in the same run from synchronizing successfully.

## partial-outcome Partial run outcome

A sync run has outcome `PARTIAL` when at least one record succeeds and at least one record fails.
