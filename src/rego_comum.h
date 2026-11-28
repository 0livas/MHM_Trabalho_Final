#pragma once

#include "solution.h"

#include <cstdint>
#include <cstdlib>
#include <limits>
#include <stdexcept>

struct CommonModel {
    unsigned slots = 0;
    unsigned horizon = 0;
    unsigned budget = 0;
    unsigned attempts = 0;
    unsigned rejected = 0;
    std::int64_t scale = 0;
    std::vector<unsigned> durations, peak_prefix;
    std::vector<std::pair<std::int64_t, std::int64_t>> prices;

    void load() {
        const char *model_file = std::getenv("REGO_COMMON_MODEL");
        const char *budget_arg = std::getenv("REGO_COMMON_BUDGET");
        if (!model_file || !budget_arg) throw std::runtime_error("Missing common-model settings");
        std::ifstream input(model_file);
        if (!(input >> slots >> scale) || slots == 0 || scale <= 0)
            throw std::runtime_error("Invalid common-model file");
        budget = static_cast<unsigned>(std::stoul(budget_arg));
        horizon = slots * Instance::num_days;
        Instance::num_planning_horizon = slots;
        for (unsigned machine = 1; machine <= Instance::num_machine; ++machine)
            std::fill(Instance::m_setup_time[machine][0].begin(),
                      Instance::m_setup_time[machine][0].end(), 0);
        durations.resize(Instance::num_machine * Instance::num_jobs * Instance::num_mode_op);
        for (auto &duration : durations) input >> duration;
        prices.resize(Instance::num_machine * Instance::num_mode_op);
        for (auto &price : prices) input >> price.first >> price.second;
        if (!input) throw std::runtime_error("Incomplete common-model file");
        peak_prefix.assign(horizon + 1, 0);
        for (unsigned day = 0; day < Instance::num_days; ++day) {
            ++Instance::v_peak_end[day];
            for (unsigned slot = Instance::v_peak_start[day]; slot < Instance::v_peak_end[day]; ++slot)
                peak_prefix.at(slot + 1) = 1;
        }
        for (unsigned slot = 1; slot <= horizon; ++slot) peak_prefix[slot] += peak_prefix[slot - 1];
    }

    unsigned duration(unsigned machine, unsigned job, unsigned mode) const {
        return durations[((machine - 1) * Instance::num_jobs + job - 1) * Instance::num_mode_op + mode - 1];
    }

    std::int64_t cost(unsigned machine, unsigned job, unsigned mode, unsigned start) const {
        const unsigned length = duration(machine, job, mode);
        const unsigned peak = peak_prefix[std::min(horizon, start + length)] -
                              peak_prefix[std::min(horizon, start)];
        const auto &price = prices[(machine - 1) * Instance::num_mode_op + mode - 1];
        return peak * price.first + (length - peak) * price.second;
    }

    void evaluate(Solution &candidate) {
        if (attempts == budget) throw std::runtime_error("Candidate budget exceeded");
        ++attempts;
        unsigned makespan = 0, count = 0;
        std::int64_t energy = 0;
        std::vector<bool> seen(Instance::num_jobs + 1, false);
        for (unsigned machine = 1; machine <= Instance::num_machine; ++machine) {
            unsigned previous = 0, end = 0;
            for (unsigned job : candidate.scheduling[machine]) {
                if (job == 0 || job > Instance::num_jobs || seen[job]) return reject(candidate);
                const unsigned mode = candidate.job_mode_op[job];
                const unsigned start = candidate.H1[job];
                if (mode == 0 || mode > Instance::num_mode_op || start > horizon ||
                    start < end + Instance::m_setup_time[machine][previous][job]) return reject(candidate);
                end = start + duration(machine, job, mode);
                if (end > horizon || candidate.job_end_time1[job] != end) return reject(candidate);
                energy += cost(machine, job, mode, start);
                seen[job] = true;
                previous = job;
                ++count;
            }
            makespan = std::max(makespan, end);
        }
        if (count != Instance::num_jobs) return reject(candidate);
        candidate.makeSpan = makespan;
        candidate.TEC = static_cast<double>(energy);
    }

private:
    void reject(Solution &candidate) {
        ++rejected;
        candidate.makeSpan = std::numeric_limits<unsigned>::max();
        candidate.TEC = std::numeric_limits<double>::max();
    }
};

extern CommonModel common_model;
