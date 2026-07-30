/*
 * Test Configuration for AI Training Admin Dashboard
 * This file provides the necessary configuration and setup for comprehensive unit testing
 */

// Import required testing libraries
import { vi } from 'vitest';

// Mock API client for consistent testing
export const mockApiClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
};

// Mock database connection for backend tests
export const mockDatabaseConnection = {
    execute: vi.fn(),
    fetchall: vi.fn(),
    scalar: vi.fn(),
    commit: vi.fn(),
    rollback: vi.fn(),
};

// Test data fixtures
export const testJobData = [
    {
        id: 1,
        task_type: 'weight_optimization',
        model_name: 'BERT-27q',
        parameters: 1000000000,
        qubits: 27,
        engine_type: 'vita',
        amplitude: 0.95,
        iterations: 100,
        execution_time_ms: 12.4,
        energy_multiplier: 0.000026,
        cost_saved_usd: 1234.56,
        created_at: '2026-04-21T10:30:00',
        status: 'completed',
        user_id: 123,
        priority: 'high'
    },
    {
        id: 2,
        task_type: 'neural_architecture_search',
        model_name: 'GPT-2-31q',
        parameters: 1500000000,
        qubits: 31,
        engine_type: 'omega',
        amplitude: 0.87,
        iterations: 75,
        execution_time_ms: 15.2,
        energy_multiplier: 0.000028,
        cost_saved_usd: 1456.78,
        created_at: '2026-04-21T11:45:00',
        status: 'running',
        user_id: 456,
        priority: 'medium'
    }
];

// Security test data - SQL injection attempts
export const sqlInjectionAttempts = [
    "'; DROP TABLE ai_training_jobs; --",
    "' OR '1'='1",
    "1; SELECT * FROM users; --",
    "' UNION SELECT username, password FROM users --",
    "<script>alert('xss')</script>",
    "javascript:alert('xss')"
];

// Boundary test values
export const boundaryTestValues = {
    minParameters: 0,
    maxParameters: Number.MAX_SAFE_INTEGER,
    minQubits: 0,
    maxQubits: Number.MAX_SAFE_INTEGER,
    minExecutionTime: 0.0,
    maxExecutionTime: Number.MAX_SAFE_INTEGER,
    minCostSaved: 0.0,
    maxCostSaved: Number.MAX_SAFE_INTEGER,
    minAmplitude: 0.0,
    maxAmplitude: 1.0,
    minIterations: 0,
    maxIterations: Number.MAX_SAFE_INTEGER,
    minEnergyMultiplier: 0.0,
    maxEnergyMultiplier: Number.MAX_SAFE_INTEGER
};

// Valid filter values
export const validFilterValues = {
    status: ['completed', 'failed', 'running', 'queued'],
    taskType: [
        'weight_optimization',
        'neural_architecture_search',
        'hyperparameter_optimization',
        'model_pruning',
        'curriculum_optimization'
    ],
    priority: ['low', 'medium', 'high', 'critical']
};

// Helper function to create mock API responses
export function createMockApiResponse(data: any, success: boolean = true) {
    return {
        data: {
            success,
            count: Array.isArray(data) ? data.length : 1,
            total_count: Array.isArray(data) ? data.length : 1,
            jobs: Array.isArray(data) ? data : [data]
        }
    };
}

// Helper function to validate security requirements
export function validateSecurityRequirements(testResult: any) {
    // Check that no sensitive information is leaked in error messages
    if (testResult.error && typeof testResult.error === 'string') {
        const sensitivePatterns = ['password', 'secret', 'key', 'database', 'connection'];
        for (const pattern of sensitivePatterns) {
            if (testResult.error.toLowerCase().includes(pattern)) {
                throw new Error(`Security violation: Sensitive information '${pattern}' found in error message`);
            }
        }
    }

    // Check that all filters are properly validated
    if (testResult.filters) {
        for (const [filterName, value] of Object.entries(testResult.filters)) {
            if (value !== undefined && value !== null && value !== '') {
                // Validate numeric filters are numbers
                if (['min_parameters', 'max_parameters', 'min_qubits', 'max_qubits',
                    'min_execution_time', 'max_execution_time', 'min_cost_saved', 'max_cost_saved',
                    'min_energy_multiplier', 'max_energy_multiplier', 'min_amplitude', 'max_amplitude',
                    'min_iterations', 'max_iterations'].includes(filterName)) {
                    if (typeof value !== 'number' && isNaN(Number(value))) {
                        throw new Error(`Security violation: Invalid numeric value for ${filterName}: ${value}`);
                    }
                }
            }
        }
    }
}

// Export for use in test files
export default {
    mockApiClient,
    mockDatabaseConnection,
    testJobData,
    sqlInjectionAttempts,
    boundaryTestValues,
    validFilterValues,
    createMockApiResponse,
    validateSecurityRequirements
};