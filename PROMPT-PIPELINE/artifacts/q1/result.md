# Kafka Consumer Group Rebalancing and Duplicate Message Processing

## Overview

Consumer group rebalancing is a critical mechanism in Apache Kafka that redistributes partition assignments among consumers when the consumer group membership changes. While essential for fault tolerance and scalability, rebalancing can lead to duplicate message processing if not properly handled.

## What is Consumer Group Rebalancing?

### Definition
Rebalancing is the process of transferring partition ownership from one consumer to another when:
- A new consumer joins the group
- An existing consumer leaves the group (gracefully or due to failure)
- A consumer is considered dead (no heartbeat within `session.timeout.ms`)

### The Rebalancing Process

```
Trigger Event
    ↓
Consumer/Broker detects membership change
    ↓
Coordinator selects a new leader consumer
    ↓
Leader generates new partition assignment
    ↓
Assignment distributed to all consumers
    ↓
Consumers revoke old partitions
    ↓
Consumers begin consuming from new partitions
```

### Rebalancing Phases

1. **Revocation Phase**: Current consumers stop consuming and commit their offsets
2. **Assignment Phase**: New partition assignments are distributed
3. **Offset Management**: Consumers use committed offsets to resume consumption
4. **Resumption Phase**: Consumers begin fetching from newly assigned partitions

## Root Cause of Duplicate Processing

### The Fundamental Problem

Duplicate messages occur due to a **gap between offset commits and actual processing completion**:

```
Timeline of duplicate scenario:

Consumer A processes messages offset 100-110
    ↓
Consumer commits offset 110 (indicating "processed up to 110")
    ↓
Consumer processes offset 111 (not yet committed)
    ↓
REBALANCING TRIGGERED
    ↓
Consumer A crashes/revoked before committing offset 111
    ↓
Partition reassigned to Consumer B
    ↓
Consumer B reads last committed offset: 110
    ↓
Consumer B starts from offset 111 and processes again
    ↓
Offset 111 is now processed TWICE
```

## When Rebalancing Causes Duplicates

### 1. **Unsynchronized Commits**
When consumers process messages but haven't committed offsets yet:

```
Auto-commit interval = 5 seconds
Process time = 1 second per message
Rebalance triggers after 3 seconds

Result:
- Processed messages but only some are committed
- Uncommitted messages will be reprocessed
```

### 2. **Long Processing Times**
If message processing takes longer than rebalancing intervals:

```
Consumer A:
- Fetches offset 100-110
- Starts processing (takes 30 seconds)
- Rebalance triggers after 10 seconds
- Partition revoked mid-processing
- Consumer B takes over, reprocesses from last committed offset

Duplicate Range: Offsets currently being processed
```

### 3. **Timeout-Induced Rebalancing**
A consumer appears dead when it can't send heartbeats:

```
Long GC pause (50 seconds) → No heartbeat sent
session.timeout.ms = 30 seconds
Coordinator marks consumer as dead
Rebalance initiated while consumer still processing
Consumer recovers but partition already reassigned
Consumer resumes from old committed offset → duplicates
```

### 4. **Graceful Shutdown During Rebalancing**
Consumer stops mid-rebalancing without final offset commit:

```
Consumer receives shutdown signal
Currently processing offset 105
Shutdown doesn't wait for offset commit
Rebalance completes, new consumer starts from offset 100
Result: Offsets 100-105 reprocessed
```

### 5. **Network Partitions**
Transient connectivity issues prevent offset commits:

```
Consumer processes and wants to commit offset 150
Broker is temporarily unreachable (500ms)
Consumer still writing to external system
Connection restores, consumer crashes before retry
Partition reassigned to another consumer
New consumer starts from last known committed offset (140)
Result: Offsets 141-150 reprocessed
```

## Key Configuration Parameters

| Parameter | Default | Impact |
|-----------|---------|--------|
| `enable.auto.commit` | true | Auto-commit timing affects duplicate window |
| `auto.commit.interval.ms` | 5000 | Longer interval = larger duplicate window |
| `session.timeout.ms` | 10000 | Shorter timeout = more frequent rebalances |
| `heartbeat.interval.ms` | 3000 | Must be < session.timeout.ms (usually 1/3) |
| `max.poll.interval.ms` | 300000 | Max time between polls before considered dead |
| `max.poll.records` | 500 | Batch size affects commit frequency |

## Mitigating Duplicate Message Processing

### Strategy 1: Use Manual Offset Commits (At-Least-Once)
Commit offsets **only after** processing completes:

```
while (true) {
    records = consumer.poll(Duration.ofMillis(100));
    for (record : records) {
        processMessage(record);  // Process first
    }
    consumer.commitSync();  // Commit after processing
}
```

**Trade-off**: Slower, but guarantees no gaps between processing and commits.

### Strategy 2: Use Idempotent Processing (Exactly-Once Semantics)
Design downstream systems to handle duplicates:

```
// Store message ID with processing result
Map<String, ProcessedMessage> cache = new HashMap<>();

for (ConsumerRecord record : records) {
    String messageId = record.value().getId();
    
    if (!cache.containsKey(messageId)) {
        processMessage(record);
        cache.put(messageId, result);
    }
    // If already processed, skip (idempotent)
}

consumer.commitSync();
```

### Strategy 3: Transactional Processing
Commit offsets and process results atomically:

```
// Use transactions to ensure atomic commit
try (Producer<K, V> producer = new KafkaProducer<>(props)) {
    for (ConsumerRecord record : records) {
        processMessage(record);
        
        // Write result and commit offset in same transaction
        ProducerRecord result = new ProducerRecord<>("output-topic", 
            transformedValue);
        producer.send(result);
    }
    // Both offset commit and output write are atomic
    consumer.commitSync();
}
```

### Strategy 4: Optimize Rebalancing Configuration

```properties
# Reduce timeout-induced rebalances (increase stability)
session.timeout.ms=30000
heartbeat.interval.ms=10000

# Reduce automatic commit window
enable.auto.commit=true
auto.commit.interval.ms=1000

# Increase max.poll.interval to handle long processing
max.poll.interval.ms=600000

# Reduce batch size if processing per-message is long
max.poll.records=100
```

### Strategy 5: Graceful Shutdown Hooks

```
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    // Allow final offset commit before shutdown
    consumer.commitSync();
    consumer.close(Duration.ofSeconds(30));
}));
```

## Real-World Example: Duplicate Scenario

```
Scenario: Order Processing Consumer

Initial State:
- Consumer A processing orders
- Last committed offset: 500
- Processing orders 501-510

Timeline:
09:00:00 - Order 501 processed (not yet committed)
09:00:01 - Order 502 processed
09:00:02 - Order 503 processed (written to database)
09:00:03 - REBALANCE TRIGGERED (Consumer B joins group)
09:00:03 - Consumer A revoked mid-processing
          - Last committed offset: 500
          - Uncommitted offsets: 501-503
09:00:04 - Partition reassigned to Consumer B
09:00:04 - Consumer B starts from offset 501
09:00:05 - Consumer B processes orders 501-503 AGAIN

Result:
Orders 501-503 are charged twice!
Order IDs: same message, different processing
```

## Detection and Monitoring

### Key Metrics to Track

1. **Rebalance Latency**: How long rebalancing takes
   ```
   High latency → larger duplicate window
   ```

2. **Offset Lag**: Committed offset vs. latest offset
   ```
   Large lag → more unprocessed messages if crash occurs
   ```

3. **Consumer Lag**: Difference between consumed and committed
   ```
   consumer.committed_offset - consumer.position
   ```

4. **Rebalance Frequency**: How often rebalancing occurs
   ```
   High frequency → instability, many duplicate chances
   ```

### Monitoring Query Example

```
// Track rebalance events
metrics.counter("consumer.rebalance.total").increment();

// Track lag per partition
metrics.gauge("consumer.offset.lag", 
    currentOffset - committedOffset);

// Track uncommitted messages
metrics.gauge("consumer.uncommitted.messages",
    currentOffsetBeforeRebalance - lastCommittedOffset);
```

## Best Practices Summary

| Practice | Benefit | Complexity |
|----------|---------|-----------|
| Manual sync commits | Zero duplicate window | Medium |
| Idempotent processing | Handles duplicates gracefully | High |
| Transaction support | Atomic writes + commits | Medium |
| Graceful shutdown | Minimizes in-flight messages | Low |
| Tuned timeouts | Reduces rebalance frequency | Low |
| Exactly-once semantics | Strongest guarantee | Very High |

## Conclusion

Kafka's at-least-once delivery guarantee means duplicates are **inevitable** during rebalancing. The key strategies are:

1. **Minimize the duplicate window** through aggressive offset commits
2. **Make processing idempotent** so duplicates don't cause issues
3. **Use transactions** for atomic processing and offset updates
4. **Tune configuration** to reduce rebalance frequency
5. **Implement graceful shutdown** to commit final offsets

Choosing the right approach depends on your use case:
- **Financial systems**: Use exactly-once semantics with transactions
- **Analytics/Aggregations**: Make processing idempotent
- **Real-time dashboards**: Accept duplicates but deduplicate downstream
- **Log processing**: Use at-least-once with manual commits
