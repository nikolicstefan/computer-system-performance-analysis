import heapq
import os
import random
from collections import deque
from dataclasses import dataclass, field
from enum import Enum

import numpy as np

from analytical import calculate_a_max, calculate_Lr
from network import build_network
from params import (
    DEFAULT_SIMULATION_RUNS,
    DEFAULT_SIMULATION_TIME,
    NODE_NAMES,
    OUT_DIR,
    K,
    R,
)
from utils import (
    build_metrics_row,
    build_relative_error_rows,
    write_metrics_to_excel,
)


class Node:
    def __init__(self, id, name, mean_service_time):
        self.id = id
        self.name = name
        self.mean_service_time = mean_service_time

        self.queue = deque()

        self.is_busy = False
        self.current_jobs = 0
        self.service_start_time = None
        self.last_event_time = None

        self.busy_time = 0.0
        self.completed_jobs = 0
        self.area_jobs = 0.0

    def update_busy_time(self, current_time):
        self.busy_time += current_time - self.service_start_time

    def update_area_jobs(self, current_time):
        self.area_jobs += self.current_jobs * (current_time - self.last_event_time)
        self.last_event_time = current_time


@dataclass
class Job:
    id: int
    ext_arrival_time: float


class EventType(Enum):
    EXT_ARRIVAL = "ext_arrival"
    INT_ARRIVAL = "int_arrival"
    DEPARTURE = "departure"


@dataclass(order=True)
class Event:
    time: float
    type: EventType = field(compare=False)
    job: Job = field(compare=False)
    node: Node = field(compare=False)


class Simulator:
    def __init__(self, k, alpha, P, S, simulation_time=DEFAULT_SIMULATION_TIME):
        self.k = k
        self.ext_arrival_rate = alpha

        self.P = P
        self.S = S

        self.simulation_time = simulation_time

        self.nodes =[
            Node(
                id = i,
                name=NODE_NAMES[i],
                mean_service_time=self.S[i],
            )
            for i in range(len(self.S))
        ]

        self.time = 0.0
        self.events = []

        self.is_warmup_over = False

        self.generated_jobs = 0
        self.completed_jobs = 0
        self.total_response_time = 0.0

    def generate_job(self, ext_arrival_time):
        self.generated_jobs += 1

        return Job(
            id=self.generated_jobs,
            ext_arrival_time=ext_arrival_time,
        )

    def schedule(self, event):
        heapq.heappush(self.events, event)

    def next_event(self):
        return heapq.heappop(self.events)

    def schedule_next_ext_arrival(self):
        # X ~ Exp(lambda)
        # E(X) = 1 / lambda
        # interarrival_time ~ Exp(ext_arrival_rate)
        # E(interarrival_time) = 1 / ext_arrival_rate = 1 / lambda
        # lambda = ext_arrival_rate = alpha

        interarrival_time = random.expovariate(self.ext_arrival_rate)
        ext_arrival_time = self.time + interarrival_time

        job = self.generate_job(ext_arrival_time=ext_arrival_time)

        self.schedule(
            Event(
                time=ext_arrival_time,
                type=EventType.EXT_ARRIVAL,
                job=job,
                node=self.nodes[0],
            )
        )

    def start_service(self, job, node):
        node.is_busy = True

        if self.is_warmup_over:
            node.service_start_time = self.time

        # X ~ Exp(lambda)
        # E(X) = 1 / lambda
        # service_time ~ Exp(service_rate), service_rate = mu
        # E(service_time) = 1 / service_rate = mean_service_time = 1 / lambda
        # lambda = 1 / mean_service_time

        service_time = random.expovariate(1 / node.mean_service_time)

        self.schedule(
            Event(
                time=self.time + service_time,
                type=EventType.DEPARTURE,
                job=job,
                node=node,
            )
        )

    def choose_next_node(self, current_node):
        probs = self.P[current_node.id]

        r = random.random()
        cumul_p = 0.0

        for i, p in enumerate(probs):
            cumul_p += p
            if r < cumul_p:
                return self.nodes[i]

        return None

    def handle_arrival(self, event):
        if self.is_warmup_over:
            event.node.update_area_jobs(current_time=self.time)

        event.node.current_jobs += 1

        if not event.node.is_busy:
            self.start_service(
                job=event.job,
                node=event.node,
            )
        else:
            event.node.queue.append(event.job)

    def handle_departure(self, event):
        if self.is_warmup_over:
            event.node.update_area_jobs(current_time=self.time)
            event.node.update_busy_time(current_time=self.time)
            event.node.completed_jobs += 1

            event.node.service_start_time = None

        event.node.is_busy = False
        event.node.current_jobs -= 1

        if event.node.queue:
            job = event.node.queue.popleft()

            self.start_service(
                job=job,
                node=event.node,
            )

        next_node = self.choose_next_node(event.node)

        if next_node is not None:
            self.schedule(
                Event(
                    time=self.time,
                    type=EventType.INT_ARRIVAL,
                    job=event.job,
                    node=next_node,
                )
            )
        elif self.is_warmup_over:
            self.completed_jobs += 1
            self.total_response_time += self.time - event.job.ext_arrival_time

    def run(self):
        warmup_time = self.simulation_time / 3

        self.schedule_next_ext_arrival()

        while self.events:
            event = self.next_event()

            if not self.is_warmup_over and event.time > warmup_time:
                self.is_warmup_over = True

                for node in self.nodes:
                    node.last_event_time = warmup_time
                    if node.is_busy:
                        node.service_start_time = warmup_time

            if event.time > warmup_time + self.simulation_time:
                self.time = warmup_time + self.simulation_time

                for node in self.nodes:
                    node.update_area_jobs(current_time=self.time)
                    if node.is_busy:
                        node.update_busy_time(current_time=self.time)

                break

            self.time = event.time

            if event.type == EventType.EXT_ARRIVAL:
                self.handle_arrival(event)
                self.schedule_next_ext_arrival()
            elif event.type == EventType.INT_ARRIVAL:
                self.handle_arrival(event)
            elif event.type == EventType.DEPARTURE:
                self.handle_departure(event)

    def calculate_metrics(self):
        metrics = []
        utils = []

        for node in self.nodes:
            throughput = node.completed_jobs / self.simulation_time
            utilization = node.busy_time / self.simulation_time
            mean_jobs = node.area_jobs / self.simulation_time

            metrics.append({
                "throughput": throughput,
                "utilization": utilization,
                "mean_jobs": mean_jobs,
            })

            utils.append(utilization)

        if self.completed_jobs > 0:
            mean_response_time = self.total_response_time / self.completed_jobs
        else:
            mean_response_time = 0.0

        return metrics, mean_response_time, utils


def determine_bottlenecks(utils):
    max_utilization = max(utils)

    return [
        i
        for i, utilization in enumerate(utils)
        if np.isclose(utilization, max_utilization)
    ]


if __name__ == "__main__":
    text = input(
        f"Enter simulation time in minutes [default: {DEFAULT_SIMULATION_TIME}]: "
    ).strip()

    if text:
        simulation_time = float(text) * 60
    else:
        simulation_time = float(DEFAULT_SIMULATION_TIME) * 60

    simulation_runs = DEFAULT_SIMULATION_RUNS

    single_run_metrics_rows = []
    multi_run_metrics_rows = []

    for k in K:
        P, A, S = build_network(k)
        Lr = calculate_Lr(P, A)
        alpha_max, _ = calculate_a_max(Lr, S)

        for r in R:
            alpha = r * alpha_max

            multi_run_metrics_sum = [
                {
                    "throughput": 0.0,
                    "utilization": 0.0,
                    "mean_jobs": 0.0,
                }
                for _ in range(len(S))
            ]

            mean_response_time_sum = 0.0

            for i in range(simulation_runs):
                simulator = Simulator(
                    k=k,
                    alpha=alpha,
                    P=P,
                    S=S,
                    simulation_time=simulation_time,
                )

                simulator.run()

                metrics, mean_response_time, utils = simulator.calculate_metrics()

                if i == 0:
                    bottlenecks = determine_bottlenecks(utils=utils)

                    single_run_metrics_row = build_metrics_row(
                        k=k,
                        r=r,
                        a_max=alpha_max,
                        a=alpha,
                        T=mean_response_time,
                        metrics=metrics,
                        bottlenecks=bottlenecks,
                    )

                    single_run_metrics_rows.append(single_run_metrics_row)

                for j in range(len(metrics)):
                    multi_run_metrics_sum[j]["throughput"] += metrics[j]["throughput"]
                    multi_run_metrics_sum[j]["utilization"] += metrics[j]["utilization"]
                    multi_run_metrics_sum[j]["mean_jobs"] += metrics[j]["mean_jobs"]

                mean_response_time_sum += mean_response_time

            multi_run_metrics = []
            multi_run_utils = []

            for m in multi_run_metrics_sum:
                mean_throughput = m["throughput"] / simulation_runs
                mean_utilization = m["utilization"] / simulation_runs
                mean_mean_jobs = m["mean_jobs"] / simulation_runs

                multi_run_metrics.append({
                    "throughput": mean_throughput,
                    "utilization": mean_utilization,
                    "mean_jobs": mean_mean_jobs,
                })

                multi_run_utils.append(mean_utilization)

            mean_mean_response_time = mean_response_time_sum / simulation_runs

            bottlenecks = determine_bottlenecks(utils=multi_run_utils)

            multi_run_metrics_row = build_metrics_row(
                k=k,
                r=r,
                a_max=alpha_max,
                a=alpha,
                T=mean_mean_response_time,
                metrics=multi_run_metrics,
                bottlenecks=bottlenecks,
            )

            multi_run_metrics_rows.append(multi_run_metrics_row)

    os.makedirs(OUT_DIR, exist_ok=True)

    write_metrics_to_excel("Simulation_Metrics_1_Run", single_run_metrics_rows)
    write_metrics_to_excel(f"Simulation_Metrics_{simulation_runs}_Runs", multi_run_metrics_rows)

    relative_error_1_rows = build_relative_error_rows(single_run_metrics_rows)
    relative_error_100_rows = build_relative_error_rows(multi_run_metrics_rows)

    write_metrics_to_excel("Simulation_Rel_Err_1_Run", relative_error_1_rows)
    write_metrics_to_excel(f"Simulation_Rel_Err_{simulation_runs}_Runs", relative_error_100_rows)

    print("Simulation results saved to ./output.")
