export interface Issue {
    file: string;
    issue: string;
    fix: string;
}

export interface AgentState {
    // Core identification
    project_id: string;
    agent_id?: string;
    run_id?: string;
    user_prompt: string;
    tech_stack?: string;
    start_time?: string;

    // Status & loop control
    current_status: string;
    messages: string[];
    iteration_count: number;
    max_iterations: number;
    errors: string[];
    retry_count: number;

    // Artifacts
    blueprint?: unknown;
    file_system: Record<string, string>;

    // Validation states
    security_report?: unknown;
    visual_report?: unknown;
    test_results?: unknown;
    deployment_plan?: unknown;
    screenshot_paths?: Record<number, string>;

    // Reasoning & provenance
    thought_signature?: string;
    thought_signatures?: unknown[];
    reasoning_history?: Array<Record<string, string>>;
    prior_context?: string;

    // Planning
    execution_plan?: unknown[];
    current_step_id?: string;

    // Git integration
    repo_url?: string;
    repo_path?: string;
    feature_branch?: string;
    current_branch?: string;
    commit_history?: unknown[];
    initial_commit?: string;

    // QA
    issues?: unknown[];
    analysis?: unknown;
}

export type Event =
    | { type: "log"; text: string; agent?: string; timestamp?: string }
    | { type: "status"; agent: string; status: "idle" | "running" | "success" | "error" }
    | { type: "state_update"; state: AgentState }
    | { type: "agent_log"; agent_name: string; message: string; metadata?: unknown }
    | { type: "metrics"; data: unknown };
