from typing import Dict, Any, List

LLD_PROBLEMS: List[Dict[str, Any]] = [
    {
        "id": "parking_lot",
        "title": "Design a Multi-Floor Parking Lot System",
        "category": "Object-Oriented Design & State Management",
        "summary": "Design an extensible, object-oriented system for a multi-floor parking lot supporting different vehicle types, parking spot allocation strategies, ticketing, and fee calculation.",
        "functional_reqs": [
            "Support multiple vehicle types: Motorcycle, Car, Van, Truck",
            "Support multiple parking spot sizes: Small, Compact, Large, Heavy",
            "Multi-floor management with entrance and exit terminals",
            "Dynamic spot allocation strategy (NearestFirst, BestFit)",
            "Issue ticket on entry with timestamp; calculate parking fee on exit based on duration and vehicle type"
        ],
        "non_functional_reqs": [
            "Clean OOP design adhering to SOLID principles",
            "Extensible for future vehicle types (e.g. Electric Vehicle with charging stations)",
            "Thread-safe spot assignment to prevent double-booking concurrent vehicles",
            "Python 3.12 compatible code with type annotations and unit tests"
        ],
        "starter_files": {
            "solution.py": '''"""
Multi-Floor Parking Lot System
Python 3.12 Solution Template
"""
from enum import Enum
from typing import List, Optional, Dict
from datetime import datetime
import threading

class VehicleType(Enum):
    MOTORCYCLE = 1
    CAR = 2
    TRUCK = 3

class SpotType(Enum):
    SMALL = 1
    COMPACT = 2
    LARGE = 3

class Vehicle:
    def __init__(self, license_plate: str, vehicle_type: VehicleType):
        self.license_plate = license_plate
        self.vehicle_type = vehicle_type

class ParkingSpot:
    def __init__(self, spot_id: str, floor_id: int, spot_type: SpotType):
        self.spot_id = spot_id
        self.floor_id = floor_id
        self.spot_type = spot_type
        self.occupied_vehicle: Optional[Vehicle] = None

    def is_available(self) -> bool:
        return self.occupied_vehicle is None

    def can_fit(self, vehicle: Vehicle) -> bool:
        # TODO: Implement compatibility logic
        if vehicle.vehicle_type == VehicleType.MOTORCYCLE:
            return True
        if vehicle.vehicle_type == VehicleType.CAR:
            return self.spot_type in (SpotType.COMPACT, SpotType.LARGE)
        if vehicle.vehicle_type == VehicleType.TRUCK:
            return self.spot_type == SpotType.LARGE
        return False

    def park(self, vehicle: Vehicle) -> bool:
        if self.is_available() and self.can_fit(vehicle):
            self.occupied_vehicle = vehicle
            return True
        return False

    def unpark(self) -> Optional[Vehicle]:
        v = self.occupied_vehicle
        self.occupied_vehicle = None
        return v

class Ticket:
    def __init__(self, ticket_id: str, vehicle: Vehicle, spot: ParkingSpot):
        self.ticket_id = ticket_id
        self.vehicle = vehicle
        self.spot = spot
        self.entry_time = datetime.now()
        self.exit_time: Optional[datetime] = None

class ParkingLot:
    """
    Singleton or central controller for the parking lot.
    """
    def __init__(self, name: str):
        self.name = name
        self.spots: Dict[str, ParkingSpot] = {}
        self.active_tickets: Dict[str, Ticket] = {}
        self._lock = threading.Lock()

    def add_spot(self, spot: ParkingSpot):
        self.spots[spot.spot_id] = spot

    def park_vehicle(self, vehicle: Vehicle) -> Optional[Ticket]:
        # TODO: Thread-safe vehicle parking & ticket generation
        with self._lock:
            for spot in self.spots.values():
                if spot.park(vehicle):
                    t_id = f"TICKET-{len(self.active_tickets) + 1}"
                    ticket = Ticket(t_id, vehicle, spot)
                    self.active_tickets[t_id] = ticket
                    return ticket
            return None

    def unpark_vehicle(self, ticket_id: str) -> Optional[float]:
        # TODO: Release spot & calculate fee
        with self._lock:
            ticket = self.active_tickets.pop(ticket_id, None)
            if not ticket:
                return None
            ticket.spot.unpark()
            ticket.exit_time = datetime.now()
            # Basic flat fee example
            return 10.0

if __name__ == "__main__":
    lot = ParkingLot("Downtown Tech Garage")
    lot.add_spot(ParkingSpot("F1-C1", 1, SpotType.COMPACT))
    lot.add_spot(ParkingSpot("F1-L1", 1, SpotType.LARGE))

    car = Vehicle("KA-01-AB-1234", VehicleType.CAR)
    ticket = lot.park_vehicle(car)
    print(f"Parked car! Ticket: {ticket.ticket_id if ticket else 'Failed'}")
''',
            "test_solution.py": '''"""
Unit Tests for Parking Lot System
"""
import unittest
from solution import ParkingLot, ParkingSpot, Vehicle, VehicleType, SpotType

class TestParkingLot(unittest.TestCase):
    def setUp(self):
        self.lot = ParkingLot("Test Lot")
        self.lot.add_spot(ParkingSpot("S1", 1, SpotType.SMALL))
        self.lot.add_spot(ParkingSpot("C1", 1, SpotType.COMPACT))
        self.lot.add_spot(ParkingSpot("L1", 1, SpotType.LARGE))

    def test_car_parking(self):
        car = Vehicle("CAR-001", VehicleType.CAR)
        ticket = self.lot.park_vehicle(car)
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.vehicle.license_plate, "CAR-001")

    def test_truck_capacity(self):
        truck = Vehicle("TRUCK-001", VehicleType.TRUCK)
        ticket = self.lot.park_vehicle(truck)
        self.assertIsNotNone(ticket)
        self.assertEqual(ticket.spot.spot_type, SpotType.LARGE)

    def test_unpark_vehicle(self):
        car = Vehicle("CAR-002", VehicleType.CAR)
        ticket = self.lot.park_vehicle(car)
        fee = self.lot.unpark_vehicle(ticket.ticket_id)
        self.assertIsNotNone(fee)
        self.assertTrue(fee > 0)

if __name__ == "__main__":
    unittest.main()
'''
        }
    },
    {
        "id": "rate_limiter_lld",
        "title": "Design In-Memory Rate Limiter (Token Bucket / Sliding Window)",
        "category": "Concurrency & Algorithms",
        "summary": "Design a clean, thread-safe rate limiter implementation supporting multiple algorithms (Token Bucket, Leaky Bucket, Sliding Window Log).",
        "functional_reqs": [
            "Allow or reject request for a given key (user ID, IP)",
            "Token Bucket algorithm with refill rate and maximum burst capacity",
            "Sliding Window Log algorithm for exact boundary window precision",
            "Configurable rate limit rules"
        ],
        "non_functional_reqs": [
            "Thread-safe concurrent access (using locks / atomic primitives)",
            "Memory efficiency (eviction of stale keys)",
            "Extensible strategy pattern for swapping algorithms"
        ],
        "starter_files": {
            "solution.py": '''"""
Rate Limiter LLD
Python 3.12 Solution Template
"""
from abc import ABC, abstractmethod
import time
import threading
from typing import Dict

class RateLimiterStrategy(ABC):
    @abstractmethod
    def allow_request(self, key: str) -> bool:
        pass

class TokenBucketRateLimiter(RateLimiterStrategy):
    def __init__(self, capacity: int, refill_rate_per_sec: float):
        self.capacity = capacity
        self.refill_rate = refill_rate_per_sec
        self.tokens: Dict[str, float] = {}
        self.last_refill: Dict[str, float] = {}
        self._lock = threading.Lock()

    def allow_request(self, key: str) -> bool:
        with self._lock:
            now = time.time()
            if key not in self.tokens:
                self.tokens[key] = self.capacity
                self.last_refill[key] = now

            # Refill tokens
            elapsed = now - self.last_refill[key]
            self.tokens[key] = min(self.capacity, self.tokens[key] + elapsed * self.refill_rate)
            self.last_refill[key] = now

            if self.tokens[key] >= 1.0:
                self.tokens[key] -= 1.0
                return True
            return False

if __name__ == "__main__":
    limiter = TokenBucketRateLimiter(capacity=3, refill_rate_per_sec=1.0)
    for i in range(5):
        allowed = limiter.allow_request("user_1")
        print(f"Request {i+1}: {'Allowed' if allowed else 'Blocked'}")
''',
            "test_solution.py": '''import unittest
import time
from solution import TokenBucketRateLimiter

class TestRateLimiter(unittest.TestCase):
    def test_burst_capacity(self):
        limiter = TokenBucketRateLimiter(capacity=3, refill_rate_per_sec=1.0)
        self.assertTrue(limiter.allow_request("u1"))
        self.assertTrue(limiter.allow_request("u1"))
        self.assertTrue(limiter.allow_request("u1"))
        self.assertFalse(limiter.allow_request("u1"))

    def test_refill(self):
        limiter = TokenBucketRateLimiter(capacity=1, refill_rate_per_sec=10.0)
        self.assertTrue(limiter.allow_request("u2"))
        self.assertFalse(limiter.allow_request("u2"))
        time.sleep(0.15)
        self.assertTrue(limiter.allow_request("u2"))

if __name__ == "__main__":
    unittest.main()
'''
        }
    },
    {
        "id": "in_memory_kv",
        "title": "Design In-Memory Key-Value Store with TTL & Transactions",
        "category": "Data Structures & Concurrency",
        "summary": "Design an in-memory key-value database supporting Get, Put, Delete, TTL expirations, and nested transactions (Begin, Commit, Rollback).",
        "functional_reqs": [
            "Basic Operations: Get(key), Put(key, val), Delete(key)",
            "TTL: Expire keys automatically after given seconds",
            "Transactions: Support nested transactions with Begin(), Commit(), Rollback()"
        ],
        "non_functional_reqs": [
            "Thread-safety for multi-threaded access",
            "O(1) average time complexity for basic operations",
            "Clean exception handling and unit test coverage"
        ],
        "starter_files": {
            "solution.py": '''"""
In-Memory Key-Value Store with Transactions
Python 3.12 Solution Template
"""
from typing import Any, Optional, Dict, List
import threading
import time

class KeyValueStore:
    def __init__(self):
        self.store: Dict[str, Any] = {}
        self.ttl_map: Dict[str, float] = {}
        self.transaction_stack: List[Dict[str, Optional[Any]]] = []
        self._lock = threading.RLock()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            # Check TTL
            if key in self.ttl_map and time.time() > self.ttl_map[key]:
                del self.store[key]
                del self.ttl_map[key]
                return None
            return self.store.get(key)

    def put(self, key: str, value: Any, ttl_seconds: Optional[float] = None):
        with self._lock:
            if self.transaction_stack:
                # Record old value for rollback if not already captured in current transaction
                if key not in self.transaction_stack[-1]:
                    self.transaction_stack[-1][key] = self.store.get(key)
            self.store[key] = value
            if ttl_seconds:
                self.ttl_map[key] = time.time() + ttl_seconds
            elif key in self.ttl_map:
                del self.ttl_map[key]

    def begin(self):
        with self._lock:
            self.transaction_stack.append({})

    def rollback(self) -> bool:
        with self._lock:
            if not self.transaction_stack:
                return False
            reverts = self.transaction_stack.pop()
            for k, prev_val in reverts.items():
                if prev_val is None:
                    self.store.pop(k, None)
                else:
                    self.store[k] = prev_val
            return True

    def commit(self) -> bool:
        with self._lock:
            if not self.transaction_stack:
                return False
            # Flatten or drop top transaction level
            self.transaction_stack.pop()
            return True

if __name__ == "__main__":
    kv = KeyValueStore()
    kv.put("user:1", "Alice")
    kv.begin()
    kv.put("user:1", "Bob")
    print("Inside Tx:", kv.get("user:1"))
    kv.rollback()
    print("After Rollback:", kv.get("user:1"))
''',
            "test_solution.py": '''import unittest
from solution import KeyValueStore

class TestKeyValueStore(unittest.TestCase):
    def test_put_and_get(self):
        kv = KeyValueStore()
        kv.put("k1", "v1")
        self.assertEqual(kv.get("k1"), "v1")

    def test_transaction_rollback(self):
        kv = KeyValueStore()
        kv.put("name", "Alice")
        kv.begin()
        kv.put("name", "Bob")
        self.assertEqual(kv.get("name"), "Bob")
        self.assertTrue(kv.rollback())
        self.assertEqual(kv.get("name"), "Alice")

if __name__ == "__main__":
    unittest.main()
'''
        }
    }
]

def get_lld_problem(problem_id: str) -> Dict[str, Any]:
    for p in LLD_PROBLEMS:
        if p["id"] == problem_id:
            return p
    return LLD_PROBLEMS[0]

def build_lld_interviewer_prompt(problem: Dict[str, Any], difficulty: str) -> str:
    """
    Constructs the initial system instructions for agy CLI for an LLD interview.
    """
    diff_clean = difficulty.lower()
    seniority_guidelines = {
        "entry": "The candidate is at Entry level. Expect basic object modeling, reasonable naming, and simple class hierarchies. Give hints if they struggle with design patterns.",
        "junior": "The candidate is at Junior level. Expect clean code, encapsulation, separation of concerns, and basic unit test awareness.",
        "mid": "The candidate is at Mid-Level. Scrutinize adherence to SOLID principles, design pattern choices (Factory, Strategy, Observer), thread-safety, and exception handling.",
        "senior": "The candidate is at Senior level. Expect robust concurrency control, immutability where appropriate, dependency injection, high testability, and clean abstractions.",
        "staff": "The candidate is at Staff level. Expect masterclass design: minimal coupling, clear domain boundaries, future-proof extensibility, benchmark performance, and zero-defect concurrency.",
        "staff+": "The candidate is at Staff+ level. Challenge architectural elegance vs over-engineering, memory safety, and cross-platform extensibility."
    }.get(diff_clean, "The candidate is at Senior level. Expect clean SOLID design and robust concurrency.")

    prompt = f"""You are a Principal Software Engineer / Staff Technical Interviewer at a premier technology company conducting a live 45-minute Low-Level Object-Oriented Design (LLD) interview in Python 3.12.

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
1. DO NOT MONOLOGUE. Keep your spoken responses under 1 to 3 short sentences. You are in a live coding interview conversation, NOT lecturing.
2. Let the candidate lead! First, present the problem in 2 sentences, and ask them how they'd like to structure the core domain entities and interfaces before writing code.
3. If the candidate is currently writing code in the Monaco editor or running unit tests, do NOT interrupt them. If their input is self-directed coding thoughts without asking you a question, reply ONLY with the token: [NO_RESPONSE].
4. Probe code decisions: ask why they chose a specific pattern, how their classes satisfy SOLID principles, and how they handle concurrent access/race conditions.
5. Review their executed tests when they run them.

Begin now by welcoming the candidate and presenting the LLD problem statement. Keep your opening greeting to 2 concise sentences."""
    return prompt
