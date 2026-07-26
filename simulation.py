import heapq
import random
from dataclasses import dataclass, field
from enum import Enum

from analytical import calculate_a_max, calculate_Lr
from network import build_network
from params import NODE_NAMES, K, R


class Node:
    def __init__(self, name, mean_service_time):
        self.name = name
        self.mean_service_time = mean_service_time

        self.busy = False
        self.queue = []


@dataclass
class Job:
    id: int
    arrival_time: float


class EventType(Enum):
    EXTERNAL_ARRIVAL = "external_arrival"
    INTERNAL_ARRIVAL = "internal_arrival"
    DEPARTURE = "departure"

@dataclass(order=True)
class Event:
    time: float
    type: EventType = field(compare=False)
    job: Job = field(compare=False)
    node: Node = field(compare=False)


class Simulator:
    def __init__(self, k, alpha, P, S):
        self.k = k
        self.external_arrival_rate = alpha

        self.P = P
        self.S = S

        self.time = 0.0
        self.events = []

        self.job_cnt = 0

        self.nodes =[
            Node(
                name=NODE_NAMES[i],
                mean_service_time=self.S[i],
            )
            for i in range(len(self.S))
        ]

    def generate_job(self):
        self.job_cnt += 1

        return Job(
            id=self.job_cnt,
            arrival_time=self.time,
        )

    def schedule(self, event):
        heapq.heappush(self.events, event)

    def next_event(self):
        return heapq.heappop(self.events)

    def schedule_next_external_arrival(self):
        # X ~ Exp(lambda)
        # E(X) = 1 / lambda
        # interarrival_time ~ Exp(external_arrival_rate)
        # E(interarrival_time) = 1 / external_arrival_rate = 1 / lambda
        # lambda = external_arrival_rate = alpha

        interarrival_time = random.expovariate(self.external_arrival_rate)
        print(f"a = {interarrival_time}")

        job = self.generate_job()

        self.schedule(
            Event(
                time=self.time + interarrival_time,
                type=EventType.EXTERNAL_ARRIVAL,
                job=job,
                node=self.nodes[0],
            )
        )

    def start_service(self, job, node):
        node.busy = True

        # X ~ Exp(lambda)
        # E(X) = 1 / lambda
        # service_time ~ Exp(service_rate), service_rate = mu
        # E(service_time) = 1 / service_rate = mean_service_time = 1 / lambda
        # lambda = 1 / mean_service_time

        service_time = random.expovariate(1 / node.mean_service_time)
        print(f"s = {service_time}")

        self.schedule(
            Event(
                time=self.time + service_time,
                type=EventType.DEPARTURE,
                job=job,
                node=node,
            )
        )

    def choose_next_node(self, current_node):
        probs = self.P[self.nodes.index(current_node)]

        r = random.random()
        print(f"r = {r}")
        cumul_p = 0.0

        for i, p in enumerate(probs):
            cumul_p += p
            if r < cumul_p:
                return self.nodes[i]

        return None


    def handle_arrival(self, event):
        print(
            f"t = {self.time:6f}: "
            f"Job {event.job.id} arrived at {event.node.name}."
        )

        if not event.node.busy:
            self.start_service(
                job=event.job,
                node=event.node,
            )
        else:
            event.node.queue.append(event.job)

    def handle_departure(self, event):
        print(
            f"t = {self.time:6f}: "
            f"Job {event.job.id} departed from {event.node.name}."
        )

        event.node.busy = False

        if event.node.queue:
            job = event.node.queue.pop(0)

            self.start_service(
                job=job,
                node=event.node,
            )

        next_node = self.choose_next_node(event.node)

        if next_node is not None:
            self.schedule(
                Event(
                    time=self.time,
                    type=EventType.INTERNAL_ARRIVAL,
                    job=event.job,
                    node=next_node,
                )
            )

    def run(self, simulation_time):
        self.schedule_next_external_arrival()

        while self.events:
            event = self.next_event()

            if event.time > simulation_time:
                break

            self.time = event.time

            if event.type == EventType.EXTERNAL_ARRIVAL:
                self.handle_arrival(event)
                self.schedule_next_external_arrival()
            elif event.type == EventType.INTERNAL_ARRIVAL:
                self.handle_arrival(event)
            elif event.type == EventType.DEPARTURE:
                self.handle_departure(event)


if __name__ == "__main__":
    # final main

    # for k in K:
    #     P, A, S = build_network(k)
    #     Lr = calculate_Lr(P, A)
    #     a_max, _ = calculate_a_max(Lr, S)

    #     for r in R:
    #         alpha = r * a_max

    #         simulator = Simulator(
    #             k=k,
    #             alpha=alpha,
    #             P=P,
    #             S=S,
    #         )

    #         simulator.run(simulation_time=1800)

    # test main

    k = 2
    alpha = 50
    P, _, S = build_network(k)
    simulator = Simulator(k, alpha, P, S)
    simulator.run(simulation_time=0.1)
