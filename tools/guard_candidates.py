# SPDX-License-Identifier: GPL-3.0-only
"""The order of the guard torch section's candidate bakes (tools/prepare_guard_torches.py; IMAGE-GUARD-TORCHES-SLOW-66).

A module of its own so the import-time code of prepare_guard_torches.py, which other stages' unit keys reach (the
player-view bodies import its torch equipment), stays as it was: only the guard's own keys follow this code."""


def decided(verdicts, count):
    """The candidate number whose verdict decides a guard (the first, in candidate order, that reproduces its model
    or raised an error, every candidate before it answered), COUNT when every candidate answered and none did, or
    None while a candidate before the decision is still unanswered. VERDICTS: {candidate number: verdict}, a verdict
    being {'tried': why not}, {'positions', 'steps'} or {'error': the exception}."""
    for number in range(count):
        verdict = verdicts.get(number)
        if verdict is None:
            return None
        if 'tried' not in verdict:
            return number
    return count


class CandidatePlan:
    """The order the candidate bakes of several guards start in: one unit per (guard, candidate), so the section uses
    as many cores as it has candidates, not one per guard. At most JOBS units are out at once; the next one goes to
    the guard with the fewest out (on a tie the first in the guards' order), each guard's candidates in candidate
    order; a guard gets no candidate past one whose verdict reproduced its model or raised. Fail fast: once a guard
    is decided by an error (failing), the guards after it get no more units, and the plan is done when every guard up
    to it is decided (the section stops at that guard as the guards one after the other did). With JOBS 1 that is
    exactly the serial order (guard after guard, each candidate in turn until one decides). Scheduling only: what a
    guard gets is decided over its verdicts in candidate order (prepare_guard_torches._reproduce_base), so the order
    units finish in changes nothing."""

    def __init__(self, guards, count, jobs):
        self.guards, self.count, self.jobs = list(guards), count, max(1, int(jobs))
        self.handed = {guard: 0 for guard in self.guards}
        self.out = {guard: 0 for guard in self.guards}
        self.verdicts = {guard: {} for guard in self.guards}
        self.stop = {guard: count for guard in self.guards}

    def failing(self):
        """The first guard decided by an error, or None."""
        for guard in self.guards:
            number = decided(self.verdicts[guard], self.count)
            if number is not None and number < self.count and 'error' in self.verdicts[guard][number]:
                return guard
        return None

    def wanted(self):
        """The guards still to decide: all of them, or up to the failing one."""
        failing = self.failing()
        return self.guards if failing is None else self.guards[:self.guards.index(failing) + 1]

    def take(self):
        """[(guard, candidate number)] to start now."""
        units = []
        wanted = self.wanted()
        while sum(self.out.values()) < self.jobs:
            open_ = [guard for guard in wanted if self.handed[guard] < self.stop[guard]]
            if not open_:
                break
            guard = min(open_, key=lambda g: (self.out[g], self.guards.index(g)))
            units.append((guard, self.handed[guard]))
            self.handed[guard] += 1
            self.out[guard] += 1
        return units

    def answer(self, guard, number, verdict):
        self.out[guard] -= 1
        self.verdicts[guard][number] = verdict
        if 'tried' not in verdict:
            self.stop[guard] = min(self.stop[guard], number + 1)

    def done(self):
        return all(decided(self.verdicts[guard], self.count) is not None for guard in self.wanted())
