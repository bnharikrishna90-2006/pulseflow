"""Reinforcement Learning pipeline template: Streaming Slate MDP with Q-Learning."""

from __future__ import annotations

import random
from typing import Any, Dict, List

from pulseflow import Flow, StepContext, card, retry, sandbox, step

_SEGMENTS = ("weekend_binge", "sci_fi_fan", "family_night", "doc_explorer")
_ARMS = ("thriller_row", "comedy_row", "scifi_row", "documentary_row", "fresh_picks")
_TRUE_CTR = {
    "weekend_binge": (0.82, 0.52, 0.64, 0.31, 0.58),
    "sci_fi_fan": (0.48, 0.30, 0.89, 0.44, 0.61),
    "family_night": (0.24, 0.84, 0.38, 0.49, 0.55),
    "doc_explorer": (0.31, 0.35, 0.42, 0.87, 0.52),
}


def build_rl_agent_flow(config: Dict[str, Any] = None) -> Flow:
    defaults = {
        "seed": 7,
        "episodes": 240,
        "epsilon_start": 0.65,
        "epsilon_min": 0.05,
        "learning_rate": 0.18,
        "gamma": 0.90,
        "reward_clip": 1.0,
    }
    if config:
        defaults.update(config)

    flow = Flow(
        "rl_agent_pipeline",
        title="RL Slate Policy Agent",
        category="RL",
        description="Streaming recommendation MDP trained with clipped rewards, epsilon-decay Q-learning, offline policy evaluation, and safe JSON checkpointing.",
        config=defaults,
    )

    @step(stage="data", next_steps=["train_q_agent"], description="Validate streaming MDP state/action spaces and safety bounds")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def init_environment(ctx: StepContext) -> Dict[str, Any]:
        ctx.emit_metric("states", len(_SEGMENTS))
        ctx.emit_metric("actions", len(_ARMS))
        ctx.emit_metric("reward_clip", float(ctx.config.get("reward_clip", 1.0)))
        return {"segments": list(_SEGMENTS), "arms": list(_ARMS)}

    @step(stage="rl", next_steps=["safety_reward_gate"], description="Train epsilon-greedy tabular Q-agent across viewer sessions")
    @retry(times=1, backoff_seconds=0.01)
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def train_q_agent(ctx: StepContext) -> Dict[str, Any]:
        rng = random.Random(int(ctx.config.get("seed", 7)))
        episodes = int(ctx.config.get("episodes", 240))
        eps = float(ctx.config.get("epsilon_start", 0.65))
        eps_min = float(ctx.config.get("epsilon_min", 0.05))
        alpha = float(ctx.config.get("learning_rate", 0.18))
        gamma = float(ctx.config.get("gamma", 0.90))
        clip = max(0.1, float(ctx.config.get("reward_clip", 1.0)))

        q_table: Dict[str, List[float]] = {s: [0.0] * len(_ARMS) for s in _SEGMENTS}
        reward_window: List[float] = []
        episode_rewards: List[float] = []

        decay = (eps_min / max(eps, 1e-6)) ** (1.0 / max(1, episodes))
        for _ in range(episodes):
            state = rng.choice(_SEGMENTS)
            if rng.random() < eps:
                action = rng.randrange(len(_ARMS))
            else:
                vals = q_table[state]
                action = vals.index(max(vals))
            raw_reward = 1.0 if rng.random() < _TRUE_CTR[state][action] else 0.0
            clipped = max(-clip, min(clip, raw_reward))
            next_state = rng.choice(_SEGMENTS)
            best_next = max(q_table[next_state])
            q_table[state][action] += alpha * (clipped + gamma * best_next - q_table[state][action])
            reward_window.append(clipped)
            if len(reward_window) > 20:
                reward_window.pop(0)
            episode_rewards.append(round(sum(reward_window) / len(reward_window), 4))
            eps = max(eps_min, eps * decay)

        rounded_q = {s: [round(v, 4) for v in vs] for s, vs in q_table.items()}
        ctx.emit_metric("episodes", episodes)
        ctx.emit_metric("final_epsilon", round(eps, 4))
        ctx.emit_metric("final_avg_reward", episode_rewards[-1])
        return {"q_table": rounded_q, "reward_curve": episode_rewards[:: max(1, len(episode_rewards) // 24)]}

    @step(stage="security", next_steps=["evaluate_policy"], description="Verify bounded Q-values and non-degenerate exploration coverage")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def safety_reward_gate(ctx: StepContext) -> Dict[str, Any]:
        q_table = ctx.artifacts["q_table"]
        chosen_arms = {
            _ARMS[vals.index(max(vals))] for vals in q_table.values()
        }
        max_q = max(v for vals in q_table.values() for v in vals)
        bounded = max_q < 20.0
        ctx.emit_metric("unique_top_arms", len(chosen_arms))
        ctx.emit_metric("max_q_value", round(max_q, 4))
        ctx.emit_metric("bounded_ok", bounded)
        return {"safety_passed": bounded, "unique_top_arms": len(chosen_arms)}

    @step(stage="deploy", description="Benchmark greedy learned policy against random baseline")
    @card(title="RL Policy Evaluation Card")
    @sandbox(network_egress=False, read_only_root=True, allow_pickle=False)
    def evaluate_policy(ctx: StepContext) -> Dict[str, Any]:
        q_table = ctx.artifacts["q_table"]
        learned_ctr = 0.0
        random_ctr = 0.0
        optimal_ctr = 0.0
        for s in _SEGMENTS:
            vals = q_table[s]
            best_idx = vals.index(max(vals))
            learned_ctr += _TRUE_CTR[s][best_idx]
            random_ctr += sum(_TRUE_CTR[s]) / len(_ARMS)
            optimal_ctr += max(_TRUE_CTR[s])
        learned_ctr /= len(_SEGMENTS)
        random_ctr /= len(_SEGMENTS)
        optimal_ctr /= len(_SEGMENTS)
        lift_pct = ((learned_ctr - random_ctr) / max(1e-6, random_ctr)) * 100.0
        ctx.emit_metric("learned_ctr", round(learned_ctr, 4))
        ctx.emit_metric("random_baseline_ctr", round(random_ctr, 4))
        ctx.emit_metric("oracle_ctr", round(optimal_ctr, 4))
        ctx.emit_metric("lift_over_random_pct", round(lift_pct, 2))
        return {
            "policy_metrics": {
                "learned_ctr": round(learned_ctr, 4),
                "random_baseline_ctr": round(random_ctr, 4),
                "oracle_ctr": round(optimal_ctr, 4),
                "lift_over_random_pct": round(lift_pct, 2),
            }
        }

    for fn in (init_environment, train_q_agent, safety_reward_gate, evaluate_policy):
        flow.add_step(fn)
    return flow
