"""Direct test of AI training engine + DB save (bypass middleware)"""
import asyncio
import json
import time
import math


async def test():
    from core.ai_training_engine import AITrainingEngine, TrainingTask
    from api.db.database import get_db_context
    from sqlalchemy import text

    engine = AITrainingEngine()

    print("="*60)
    print("AI Training Engine + PostgreSQL Direct Test")
    print("="*60)

    # Test 1: BERT-scale weight optimization
    print("\n🧪 Test 1: BERT (110M params)")
    qubits = max(2, math.ceil(math.log2(110_000_000)))
    result = engine.train_model(
        task=TrainingTask.WEIGHT_OPTIMIZATION,
        n_params=110_000_000,
        model_name="bert-base"
    )

    print(f"✅ Success!")
    print(f"   Qubits: {result.qubits_used}")
    print(f"   Amplitude: {result.amplitude}")
    print(f"   Engine: {result.engine}")
    print(f"   Time: {result.computation_time_ms:.2f} ms")
    print(f"   Cost saved: ${result.cost_saved_usd:,.2f}")

    # Save to DB
    async with get_db_context() as session:
        await session.execute(text(
            """
            INSERT INTO ai_training_jobs (
                task_type, model_name, parameters, qubits,
                engine_type, amplitude, iterations,
                execution_time_ms, energy_multiplier,
                cost_saved_usd, result_json, status
            ) VALUES (:task_type, :model_name, :parameters, :qubits,
                :engine_type, :amplitude, :iterations,
                :execution_time_ms, :energy_multiplier,
                :cost_saved_usd, :result_json, :status)
            """
        ), {
            'task_type': 'weight_optimization',
            'model_name': 'bert-base',
            'parameters': 110_000_000,
            'qubits': result.qubits_used,
            'engine_type': result.engine,
            'amplitude': result.amplitude,
            'iterations': 1,
            'execution_time_ms': result.computation_time_ms,
            'energy_multiplier': result.displacement_factor,
            'cost_saved_usd': result.cost_saved_usd,
            'result_json': json.dumps({
                'qubits': result.qubits_used,
                'amplitude': result.amplitude,
                'engine': result.engine
            }),
            'status': 'completed'
        })
    print("   💾 Saved to PostgreSQL!")

    # Test 2: GPT-4 scale
    print("\n🧪 Test 2: GPT-4 (1.8T params)")
    result = engine.train_model(
        task=TrainingTask.WEIGHT_OPTIMIZATION,
        n_params=1_800_000_000_000,
        model_name="gpt4-scale"
    )

    print(f"✅ Success!")
    print(f"   Qubits: {result.qubits_used}")
    print(f"   Amplitude: {result.amplitude}")
    print(f"   Displacement: {result.displacement_factor:,.0f}×")
    print(f"   Cost saved: ${result.cost_saved_usd:,.2f}")

    async with get_db_context() as session:
        await session.execute(text("""
            INSERT INTO ai_training_jobs (
                task_type, model_name, parameters, qubits,
                engine_type, amplitude, iterations,
                execution_time_ms, energy_multiplier,
                cost_saved_usd, result_json, status
            ) VALUES (:task_type, :model_name, :parameters, :qubits,
                :engine_type, :amplitude, :iterations,
                :execution_time_ms, :energy_multiplier,
                :cost_saved_usd, :result_json, :status)
        """), {
            'task_type': 'weight_optimization',
            'model_name': 'gpt4-scale',
            'parameters': 1_800_000_000_000,
            'qubits': result.qubits_used,
            'engine_type': result.engine,
            'amplitude': result.amplitude,
            'iterations': 1,
            'execution_time_ms': result.computation_time_ms,
            'energy_multiplier': result.displacement_factor,
            'cost_saved_usd': result.cost_saved_usd,
            'result_json': json.dumps({'qubits': result.qubits_used}),
            'status': 'completed'
        })
    print("   💾 Saved to PostgreSQL!")

    # Test 3: NAS
    print("\n🧪 Test 3: Neural Architecture Search (LLaMA-7B)")
    result = engine.train_model(
        task=TrainingTask.ARCHITECTURE_SEARCH,
        n_params=7_000_000_000,
        model_name="llama-7b"
    )

    print(f"✅ Success!")
    print(f"   Qubits: {result.qubits_used}")
    print(f"   Amplitude: {result.amplitude}")

    async with get_db_context() as session:
        await session.execute(text("""
            INSERT INTO ai_training_jobs (
                task_type, model_name, parameters, qubits,
                engine_type, amplitude, iterations,
                execution_time_ms, energy_multiplier,
                cost_saved_usd, result_json, status
            ) VALUES (:task_type, :model_name, :parameters, :qubits,
                :engine_type, :amplitude, :iterations,
                :execution_time_ms, :energy_multiplier,
                :cost_saved_usd, :result_json, :status)
        """), {
            'task_type': 'architecture_search',
            'model_name': 'llama-7b',
            'parameters': 7_000_000_000,
            'qubits': result.qubits_used,
            'engine_type': result.engine,
            'amplitude': result.amplitude,
            'iterations': 1,
            'execution_time_ms': result.computation_time_ms,
            'energy_multiplier': result.displacement_factor,
            'cost_saved_usd': result.cost_saved_usd,
            'result_json': json.dumps({'task': 'nas'}),
            'status': 'completed'
        })
    print("   💾 Saved to PostgreSQL!")

    # Check statistics
    print("\n📊 PostgreSQL Statistics:")
    async with get_db_context() as session:
        result = await session.execute(text("SELECT COUNT(*) FROM ai_training_jobs"))
        total = result.scalar()
        print(f"   Total jobs: {total}")

        result = await session.execute(text("""
            SELECT 
                SUM(cost_saved_usd),
                AVG(amplitude),
                task_type,
                COUNT(*)
            FROM ai_training_jobs
            GROUP BY task_type
        """))
        for row in result.fetchall():
            print(
                f"   {row[2]}: {row[3]} jobs, ${row[0]:,.2f} saved, amplitude={row[1]:.6f}")

    print("\n" + "="*60)
    print("✅ ALL TESTS COMPLETED!")
    print("="*60)

if __name__ == "__main__":
    asyncio.run(test())
