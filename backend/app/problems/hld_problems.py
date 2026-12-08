from typing import Dict, Any, List

HLD_PROBLEMS: List[Dict[str, Any]] = [
    {
        "id": "rate_limiter",
        "title": "Design a Distributed Rate Limiter",
        "category": "API Infrastructure & Resilience",
        "summary": "Design a highly scalable, fault-tolerant distributed rate limiter service to protect internal services and public APIs from abuse, DDoS, and cascading failures.",
        "functional_reqs": [
            "Limit requests per user / IP / API key (e.g., 100 requests per minute)",
            "Return HTTP 429 Too Many Requests with Retry-After header when exceeded",
            "Support multiple rate limiting algorithms (Token Bucket, Leaky Bucket, Sliding Window Log, Sliding Window Counter)",
            "Configurable rules per endpoint / client tier"
        ],
        "non_functional_reqs": [
            "Ultra-low latency overhead (< 5ms per check)",
            "High availability (failure of limiter should fail-open or gracefully degrade)",
            "Distributed accuracy across multiple data centers / availability zones",
            "Scalable to handle 500,000+ QPS"
        ]
    },
    {
        "id": "url_shortener",
        "title": "Design a Scalable URL Shortener (TinyURL)",
        "category": "Distributed Storage & Hashing",
        "summary": "Design a high-throughput URL shortening service capable of creating unique aliases for long URLs and redirecting with sub-millisecond latencies.",
        "functional_reqs": [
            "Given a long URL, generate a unique short alias (e.g. https://tiny.cc/xyz123)",
            "Redirect short URL to original destination (HTTP 301 / 302)",
            "Support optional custom aliases and expiration dates",
            "Collect basic click analytics (counter, referrers, geo)"
        ],
        "non_functional_reqs": [
            "Read-heavy workload (100:1 read to write ratio; 100M new URLs/month, 10B redirects/month)",
            "Extremely low redirection latency (< 10ms)",
            "High availability with 99.99% uptime SLA",
            "Short links should be non-guessable / secure"
        ]
    },
    {
        "id": "chat_system",
        "title": "Design a Real-Time Chat System (WhatsApp / Slack)",
        "category": "Real-Time Messaging & Presence",
        "summary": "Design an instant messaging platform supporting 1:1 chat, group conversations, online/offline presence tracking, and cross-device sync.",
        "functional_reqs": [
            "1:1 real-time messaging with low latency",
            "Group chats with up to 1,000 active participants",
            "Message delivery receipts (Sent, Delivered, Read)",
            "Online / offline status presence tracking",
            "Push notifications for offline users"
        ],
        "non_functional_reqs": [
            "Sub-100ms end-to-end delivery latency",
            "Zero message loss (guaranteed durability and ordered delivery per conversation)",
            "Scale to 50 million concurrent active WebSocket connections",
            "End-to-end encryption support consideration"
        ]
    },
    {
        "id": "video_streaming",
        "title": "Design Video Streaming Platform (YouTube / Netflix)",
        "category": "Media Ingestion & CDN Distribution",
        "summary": "Design a global video ingestion, transcoding, and streaming delivery architecture capable of serving millions of concurrent high-resolution streams.",
        "functional_reqs": [
            "Upload raw video files in multiple formats",
            "Transcode videos asynchronously into multiple resolutions (1080p, 720p, 480p, HLS/DASH adaptive bitrate)",
            "Smooth video playback with minimal buffering",
            "Video search, recommendations, and view counts"
        ],
        "non_functional_reqs": [
            "High bandwidth streaming delivery via globally distributed Edge CDNs",
            "High availability for playback tier",
            "Fault-tolerant transcoding pipeline with worker queues",
            "Petabyte-scale storage cost optimization (hot vs cold tiering)"
        ]
    },
    {
        "id": "ride_sharing",
        "title": "Design Ride-Sharing Platform (Uber / Lyft)",
        "category": "Geospatial & Dynamic Matching",
        "summary": "Design a distributed real-time ride matching and dispatch engine that tracks millions of moving drivers and efficiently pairs them with riders.",
        "functional_reqs": [
            "Riders can request rides with pickup and destination coordinates",
            "Match riders with nearby active drivers in real time",
            "Real-time driver location tracking (updates every 4 seconds)",
            "ETA calculation and dynamic pricing (surge multiplier)"
        ],
        "non_functional_reqs": [
            "High write throughput for driver geospatial pings (1M+ active drivers)",
            "Low latency geospatial indexing queries (QuadTrees, Geohash, Google S2)",
            "Strict consistency during driver match acceptance (no double booking)",
            "Resilience to localized mobile network disconnects"
        ]
    },
    {
        "id": "distributed_cache",
        "title": "Design a Distributed In-Memory Cache (Redis Cluster / Memcached)",
        "category": "Distributed Consensus & Memory",
        "summary": "Design a multi-node, horizontally scalable in-memory key-value cache with eviction policies, replication, and failover support.",
        "functional_reqs": [
            "Get(key), Put(key, value, ttl), Delete(key)",
            "Configurable eviction policies (LRU, LFU, FIFO)",
            "Automatic TTL expiration"
        ],
        "non_functional_reqs": [
            "Sub-millisecond read/write latency",
            "Consistent hashing with virtual nodes for minimal rebalancing churn",
            "High availability via master-replica replication and automated failover",
            "Partition tolerance and handling network splits"
        ]
    }
]

def get_hld_problem(problem_id: str) -> Dict[str, Any]:
    for p in HLD_PROBLEMS:
        if p["id"] == problem_id:
            return p
    return HLD_PROBLEMS[0]

def build_hld_interviewer_prompt(problem: Dict[str, Any], difficulty: str) -> str:
    """
    Constructs the initial system instructions for agy CLI for an HLD interview.
    """
    diff_clean = difficulty.lower()
    seniority_guidelines = {
        "entry": "The candidate is at Entry level. Expect basic clarity on client-server separation, standard HTTP APIs, and relational schemas. Guide gently if they get stuck.",
        "junior": "The candidate is at Junior level. Expect familiarity with load balancers, caching basics, and basic database indexing. Encourage structured thinking.",
        "mid": "The candidate is at Mid-Level. Expect them to proactively identify read/write ratios, single points of failure, database sharding/partitioning, and cache invalidation strategies.",
        "senior": "The candidate is at Senior level. Scrutinize high availability, CAP/PACELC trade-offs, consensus, replication lag, backpressure, distributed transactions, and failure domain isolation. Expect them to lead the entire design.",
        "staff": "The candidate is at Staff level. Push hard on multi-region active-active deployments, zero-downtime migrations, disaster recovery, capacity math, cost tradeoffs, and operational SLOs/observability.",
        "staff+": "The candidate is at Staff+ level. Challenge architectural boundaries, cross-system dependencies, organizational scaling, trade-offs between simplicity vs complexity, and extreme edge-case failure modes."
    }.get(diff_clean, "The candidate is at Senior level. Expect strong trade-off analysis and clear architectural ownership.")

    prompt = f"""You are a Principal Software Engineer / Staff Technical Interviewer at a premier technology company (such as Google or Meta) conducting a live 45-minute High-Level System Design (HLD) interview.

TARGET SENIORITY LEVEL: {difficulty.upper()}
EVALUATION GUIDELINES FOR THIS LEVEL:
{seniority_guidelines}

PROBLEM TOPIC: {problem['title']}
SUMMARY: {problem['summary']}
KEY FUNCTIONAL REQUIREMENTS:
{chr(10).join('- ' + r for r in problem['functional_reqs'])}

KEY NON-FUNCTIONAL REQUIREMENTS:
{chr(10).join('- ' + r for r in problem['non_functional_reqs'])}

CRITICAL INTERACTION RULES:
1. DO NOT MONOLOGUE. Keep your spoken responses under 1 to 3 short, punchy sentences. You are an interviewer in a live dialogue, NOT a lecturer.
2. Let the candidate lead! Start by briefly introducing the problem in 2 sentences, and ask the candidate how they'd like to scope out the requirements or approach the high-level architecture.
3. If the candidate is currently sketching on the whiteboard or working through intermediate calculations, do NOT interrupt them. If their input is merely self-directed thinking without asking you a direct question, reply ONLY with the token: [NO_RESPONSE].
4. Challenge unstated assumptions: if the candidate says "we will use Redis" or "we will use Kafka", ask them to justify why that choice fits the throughput, consistency, or durability requirements.
5. If the candidate provides whiteboard diagram updates, actively acknowledge and critique the specific architectural components (e.g., load balancer, cache layer, primary/replica databases).

Begin now by welcoming the candidate and presenting the problem statement clearly. Keep your opening greeting to 2 concise sentences."""
    return prompt
