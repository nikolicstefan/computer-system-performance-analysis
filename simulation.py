import heapq
import os
import random
from collections import deque
from dataclasses import dataclass, field
from enum import Enum

import numpy as np
import pandas as pd

from analytical import calculate_a_max, calculate_Lr
from network import build_network
from params import (
    DEFAULT_SIMULATION_RUNS,
    DEFAULT_SIMULATION_TIME,
    NODE_NAMES,
    OUT_DIR,
    RESULTS_XLSX_PATH,
    K,
    R,
)
from utils import build_metrics_row, build_relative_error_rows, write_metrics_to_excel


class Node:
    def __init__(self, id, name, mean_service_time):
        self.id = id
        self.name = name
        self.mean_service_time = mean_service_time

        self.queue = deque()

        self.busy = False
        self.service_start_time = None

        self.busy_time = 0.0
        self.completed_jobs = 0
        self.current_jobs = 0
        self.area_jobs = 0.0
        self.last_event_time = 0.0

    def update_busy_time(self, current_time):
        self.busy_time += current_time - self.service_start_time

    def update_area_jobs(self, current_time):
        self.area_jobs += self.current_jobs * (current_time - self.last_event_time)
        self.last_event_time = current_time


@dataclass
class Job:
    id: int
    external_arrival_time: float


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

        self.generated_jobs = 0
        self.completed_jobs = 0
        self.total_response_time = 0.0

    def generate_job(self):
        self.generated_jobs += 1

        return Job(
            id=self.generated_jobs,
            external_arrival_time=self.time,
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
        event.node.update_area_jobs(current_time=self.time)
        event.node.current_jobs += 1

        if not event.node.busy:
            self.start_service(
                job=event.job,
                node=event.node,
            )
        else:
            event.node.queue.append(event.job)

    def handle_departure(self, event):
        event.node.update_area_jobs(current_time=self.time)
        event.node.update_busy_time(current_time=self.time)
        event.node.completed_jobs += 1
        event.node.current_jobs -= 1

        event.node.busy = False
        event.node.service_start_time = None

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
                    type=EventType.INTERNAL_ARRIVAL,
                    job=event.job,
                    node=next_node,
                )
            )
        else:
            self.completed_jobs += 1
            self.total_response_time += self.time - event.job.external_arrival_time

    def finalize(self, simulation_time):
        self.time = simulation_time
        for node in self.nodes:
            node.update_area_jobs(current_time=self.time)
            if node.busy:
                node.update_busy_time(current_time=self.time)

    def run(self, simulation_time=DEFAULT_SIMULATION_TIME):
        self.schedule_next_external_arrival()

        while self.events:
            event = self.next_event()

            if event.time > simulation_time:
                self.finalize(simulation_time)
                break

            self.time = event.time

            if event.type == EventType.EXTERNAL_ARRIVAL:
                self.handle_arrival(event)
                self.schedule_next_external_arrival()
            elif event.type == EventType.INTERNAL_ARRIVAL:
                self.handle_arrival(event)
            elif event.type == EventType.DEPARTURE:
                self.handle_departure(event)

    def calculate_metrics(self):
        metrics = []
        utils = []

        for node in self.nodes:
            l_i = node.completed_jobs / self.time
            u_i = node.busy_time / self.time
            j_i = node.area_jobs / self.time

            metrics.append({
                "throughput": l_i,
                "utilization": u_i,
                "mean_jobs": j_i,
            })

            utils.append(u_i)

        if self.completed_jobs > 0:
            T = self.total_response_time / self.completed_jobs
        else:
            T = 0.0

        return metrics, T, utils


def determine_bottlenecks(utils):
    max_u = max(utils)

    return [
        i
        for i, u_i in enumerate(utils)
        if np.isclose(u_i, max_u)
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

    metrics_1_rows = []
    metrics_100_rows = []

    for k in K:
        P, A, S = build_network(k)
        Lr = calculate_Lr(P, A)
        alpha_max, _ = calculate_a_max(Lr, S)

        for r in R:
            alpha = r * alpha_max

            metrics_sum = [
                {
                    "throughput": 0.0,
                    "utilization": 0.0,
                    "mean_jobs": 0.0,
                }
                for _ in range(len(S))
            ]

            T_sum = 0.0

            for i in range(simulation_runs):
                simulator = Simulator(
                    k=k,
                    alpha=alpha,
                    P=P,
                    S=S,
                )

                simulator.run(simulation_time=simulation_time)

                metrics, T, utils = simulator.calculate_metrics()

                if i == 0:
                    bottlenecks = determine_bottlenecks(utils)
                    metrics_1_row = build_metrics_row(k, r, alpha_max, alpha, T, metrics, bottlenecks)
                    metrics_1_rows.append(metrics_1_row)

                for j in range(len(metrics)):
                    metrics_sum[j]["throughput"] += metrics[j]["throughput"]
                    metrics_sum[j]["utilization"] += metrics[j]["utilization"]
                    metrics_sum[j]["mean_jobs"] += metrics[j]["mean_jobs"]

                T_sum += T

            metrics_100 = []
            utils_100 = []

            for m in metrics_sum:
                l_i_100 = m["throughput"] / simulation_runs
                u_i_100 = m["utilization"] / simulation_runs
                j_i_100 = m["mean_jobs"] / simulation_runs

                metrics_100.append({
                    "throughput": l_i_100,
                    "utilization": u_i_100,
                    "mean_jobs": j_i_100,
                })

                utils_100.append(u_i_100)

            T_100 = T_sum / simulation_runs

            bottlenecks = determine_bottlenecks(utils_100)

            metrics_100_row = build_metrics_row(k, r, alpha_max, alpha, T_100, metrics_100, bottlenecks)
            metrics_100_rows.append(metrics_100_row)

    os.makedirs(OUT_DIR, exist_ok=True)

    write_metrics_to_excel("Simulation_Metrics_1", metrics_1_rows)
    write_metrics_to_excel(f"Simulation_Metrics_{simulation_runs}x", metrics_100_rows)

    analytical_rows = pd.read_excel(
        RESULTS_XLSX_PATH,
        sheet_name="Analytical_Metrics_Jackson",
    ).to_dict("records")

    relative_error_1_rows = build_relative_error_rows(analytical_rows, metrics_1_rows)
    relative_error_100_rows = build_relative_error_rows(analytical_rows, metrics_100_rows)

    write_metrics_to_excel("Simulation_Relative_Err_1", relative_error_1_rows)
    write_metrics_to_excel(f"Simulation_Relative_Err_{simulation_runs}x", relative_error_100_rows)

    print("Simulation results saved to ./output.")
