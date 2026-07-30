import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;
import java.time.Duration;
import java.util.*;

/**
 * Practical examples demonstrating Kafka rebalancing and duplicate message handling
 */

// ============================================================================
// EXAMPLE 1: Manual Offset Commits (Reduces Duplicate Window)
// ============================================================================
public class ManualCommitConsumer {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "manual-commit-group");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);

        // CRITICAL: Disable auto-commit to control timing
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
        consumer.subscribe(Arrays.asList("orders-topic"));

        while (true) {
            // Poll for messages
            ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(100));

            // Process messages FIRST
            for (ConsumerRecord<String, String> record : records) {
                try {
                    String orderId = record.key();
                    String orderData = record.value();

                    // Process the order (e.g., write to database)
                    processOrder(orderId, orderData);
                    System.out.println("Processed order: " + orderId +
                        " from offset " + record.offset());

                } catch (Exception e) {
                    // If processing fails, don't commit this offset
                    System.err.println("Failed to process record: " + e.getMessage());
                    // Could add retry logic here
                    break;
                }
            }

            // ONLY commit AFTER all messages in batch are processed
            try {
                consumer.commitSync();
                System.out.println("Committed offsets successfully");
            } catch (CommitFailedException e) {
                // Consumer lost partition during processing
                // Don't worry - new consumer will reprocess from last committed offset
                System.err.println("Commit failed (consumer rebalanced): " + e.getMessage());
                break;
            }
        }
    }

    private static void processOrder(String orderId, String orderData) {
        // Simulate processing: write to database, update inventory, etc.
        try {
            Thread.sleep(100); // Simulate work
            // TODO: Actual database write
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}

// ============================================================================
// EXAMPLE 2: Idempotent Processing (Handles Duplicates)
// ============================================================================
public class IdempotentConsumer {
    // In-memory cache for processed messages (use distributed cache in production)
    private static final Map<String, String> processedMessages =
        Collections.synchronizedMap(new LinkedHashMap<String, String>() {
            protected boolean removeEldestEntry(Map.Entry eldest) {
                // Keep only last 10000 processed messages
                return size() > 10000;
            }
        });

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "idempotent-group");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, true);
        props.put(ConsumerConfig.AUTO_COMMIT_INTERVAL_MS_CONFIG, 5000);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
        consumer.subscribe(Arrays.asList("orders-topic"));

        while (true) {
            ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(100));

            for (ConsumerRecord<String, String> record : records) {
                String messageId = record.key(); // Use key as unique ID
                String messageBody = record.value();

                // Check if we've already processed this message
                if (processedMessages.containsKey(messageId)) {
                    System.out.println("Duplicate detected! Message " + messageId +
                        " already processed. Skipping.");
                    continue;
                }

                try {
                    // Process message idempotently
                    String result = processMessageIdempotently(messageId, messageBody);

                    // Store that we processed this
                    processedMessages.put(messageId, result);
                    System.out.println("Processed (idempotent): " + messageId);

                } catch (Exception e) {
                    System.err.println("Processing failed: " + e.getMessage());
                }
            }
        }
    }

    private static String processMessageIdempotently(String id, String data) {
        // Design this operation to be safe if called multiple times
        // For example: INSERT OR UPDATE instead of INSERT
        // or: check if already exists before writing

        // Database example (pseudo-code):
        // INSERT INTO processed_orders (order_id, data, processed_at)
        // VALUES (?, ?, NOW())
        // ON DUPLICATE KEY UPDATE processed_at = NOW();

        return "processed_" + id;
    }
}

// ============================================================================
// EXAMPLE 3: Rebalance Listener (Detect & Handle Rebalancing)
// ============================================================================
public class RebalanceAwareConsumer {
    private static volatile boolean isRebalancing = false;
    private static Map<TopicPartition, Long> offsetsToCommit = new HashMap<>();

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "rebalance-aware-group");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);

        // Register rebalance listener
        consumer.subscribe(Arrays.asList("orders-topic"), new ConsumerRebalanceListener() {
            @Override
            public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
                System.out.println("Rebalance: Revoking partitions: " + partitions);
                isRebalancing = true;

                // CRITICAL: Commit offsets before losing partition
                try {
                    consumer.commitSync();
                    System.out.println("Successfully committed offsets before revocation");
                } catch (CommitFailedException e) {
                    System.err.println("Failed to commit during revocation: " + e.getMessage());
                }
            }

            @Override
            public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
                System.out.println("Rebalance: Assigned partitions: " + partitions);
                isRebalancing = false;

                // Check committed offset and resume from there
                for (TopicPartition partition : partitions) {
                    OffsetAndMetadata committed = consumer.committed(partition);
                    long offset = (committed != null) ? committed.offset() : 0;
                    System.out.println("Partition " + partition +
                        " will resume from offset " + offset);
                }
            }
        });

        while (true) {
            try {
                ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(100));

                if (isRebalancing) {
                    System.out.println("Rebalancing in progress, skipping processing");
                    continue;
                }

                for (ConsumerRecord<String, String> record : records) {
                    // Process message
                    processOrderSafely(record.key(), record.value());

                    // Track offset for commit
                    offsetsToCommit.put(
                        new TopicPartition(record.topic(), record.partition()),
                        record.offset() + 1
                    );
                }

                // Commit periodically
                if (!offsetsToCommit.isEmpty()) {
                    consumer.commitSync();
                    offsetsToCommit.clear();
                }

            } catch (WakeupException e) {
                System.out.println("Consumer woken up");
                break;
            }
        }

        consumer.close();
    }

    private static void processOrderSafely(String orderId, String orderData) {
        try {
            System.out.println("Processing order: " + orderId);
            // Actual processing logic
        } catch (Exception e) {
            System.err.println("Error processing order: " + e.getMessage());
        }
    }
}

// ============================================================================
// EXAMPLE 4: Graceful Shutdown (Minimize In-Flight Messages)
// ============================================================================
public class GracefulShutdownConsumer {
    private static KafkaConsumer<String, String> consumer;

    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "graceful-shutdown-group");
        props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class);
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

        consumer = new KafkaConsumer<>(props);
        consumer.subscribe(Arrays.asList("orders-topic"));

        // Register shutdown hook
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            System.out.println("Shutdown signal received. Gracefully closing...");
            try {
                // Commit any pending offsets
                consumer.commitSync();
                System.out.println("Final offsets committed");

                // Close consumer with timeout
                consumer.close(Duration.ofSeconds(30));
                System.out.println("Consumer closed successfully");
            } catch (Exception e) {
                System.err.println("Error during shutdown: " + e.getMessage());
                consumer.close(Duration.ZERO);
            }
        }));

        // Main processing loop
        while (true) {
            try {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(100));

                for (ConsumerRecord<String, String> record : records) {
                    processOrderWithErrorHandling(record);
                }

                // Commit after processing batch
                consumer.commitSync();

            } catch (WakeupException e) {
                // Consumer was woken up for shutdown
                System.out.println("Wakeup exception caught");
                break;
            }
        }
    }

    private static void processOrderWithErrorHandling(ConsumerRecord<String, String> record) {
        try {
            System.out.println("Processing: " + record.key());
            // Actual processing
        } catch (Exception e) {
            System.err.println("Failed: " + e.getMessage());
            throw new RuntimeException(e);
        }
    }
}

// ============================================================================
// EXAMPLE 5: Configuration Comparison
// ============================================================================
public class RebalancingConfigurations {

    /**
     * LOW LATENCY - Accept more duplicates for faster processing
     */
    public static Properties lowLatencyConfig() {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "low-latency-group");
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, true);
        props.put(ConsumerConfig.AUTO_COMMIT_INTERVAL_MS_CONFIG, 1000); // Commit frequently
        props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, 10000);
        props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, 3000);
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 500);
        return props;
    }

    /**
     * HIGH RELIABILITY - Minimize duplicates, accept latency
     */
    public static Properties highReliabilityConfig() {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "reliable-group");
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false); // Manual commits
        props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, 30000); // Longer timeout
        props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, 10000); // Less frequent
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 600000); // 10 minutes
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100); // Smaller batches
        return props;
    }

    /**
     * BALANCED - Trade-off between latency and reliability
     */
    public static Properties balancedConfig() {
        Properties props = new Properties();
        props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ConsumerConfig.GROUP_ID_CONFIG, "balanced-group");
        props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, true);
        props.put(ConsumerConfig.AUTO_COMMIT_INTERVAL_MS_CONFIG, 3000);
        props.put(ConsumerConfig.SESSION_TIMEOUT_MS_CONFIG, 20000);
        props.put(ConsumerConfig.HEARTBEAT_INTERVAL_MS_CONFIG, 6000);
        props.put(ConsumerConfig.MAX_POLL_INTERVAL_MS_CONFIG, 300000); // 5 minutes
        props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 250);
        return props;
    }
}
