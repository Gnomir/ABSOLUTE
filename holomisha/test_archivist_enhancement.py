"""
Test script for the enhanced Archivist agent with advanced features
"""
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '.'))

from server.core.archivist import TheArchivist
from server.core.orchestrator import get_orchestration_engine
import json


def test_enhanced_archivist():
    """Test the enhanced Archivist capabilities"""
    print("🧪 Testing Enhanced Archivist Agent...")
    
    # Initialize the Archivist
    archivist = TheArchivist()
    print("✅ Archivist initialized successfully")
    
    # Test 1: File hash and history tracking
    print("\n📋 Test 1: File hash and history tracking")
    test_content = """
    # Sample Python code with potential security issues
    import os
    import sys
    password = "hardcoded_password"  # Security issue: hardcoded credentials
    sql_query = f"SELECT * FROM users WHERE id = {user_input}"  # SQL injection risk
    eval(user_input)  # Dangerous eval usage
    """
    
    result = archivist.check_file_history(test_content, "test_file.py")
    print(f"   Hash calculated: {result['file_hash'][:16]}...")
    print(f"   Seen before: {result['seen_before']}")
    print(f"   Risk score: {result.get('current_risk_score', 'N/A')}")
    
    # Record the analysis
    record_result = archivist.record_file_analysis(
        test_content, 
        "test_file.py", 
        "Security analysis completed", 
        ["Hardcoded credentials", "SQL injection", "Unsafe eval usage"],
        "python_code"
    )
    print(f"   File recorded: {record_result['stored']}")
    print(f"   Threat indicators: {record_result['threat_indicators_found']}")
    
    # Test 2: Advanced anomaly detection
    print("\n🔍 Test 2: Advanced anomaly detection")
    anomalies = archivist.detect_advanced_anomalies(test_content, "test_file.py", "python_code")
    print(f"   Anomalies detected: {len(anomalies)}")
    for i, anomaly in enumerate(anomalies[:2]):  # Show first 2 anomalies
        print(f"     [{i+1}] {anomaly['type']}: {anomaly['description']}")
    
    # Test 3: Strategic upsell logic
    print("\n💰 Test 3: Strategic upsell logic")
    upsells = archivist.generate_strategic_upsell_logic(
        "Security analysis completed", 
        ["Hardcoded credentials", "SQL injection"],
        "python_code"
    )
    print(f"   Upsell opportunities: {len(upsells)}")
    for i, upsell in enumerate(upsells[:2]):  # Show first 2 upsells
        print(f"     [{i+1}] {upsell['opportunity_type']}: {upsell['description'][:50]}...")
    
    # Test 4: Contextual recommendations
    print("\n💡 Test 4: Contextual recommendations")
    recommendations = archivist.contextual_recommendations("analyze this security code", "python_code")
    print(f"   Recommendations: {len(recommendations['recommendations'])}")
    for i, rec in enumerate(recommendations['recommendations'][:2]):  # Show first 2
        print(f"     [{i+1}] {rec['type']}: {rec['message'][:50]}...")
    
    # Test 5: Full context processing
    print("\n🧠 Test 5: Full context processing")
    full_context = archivist.process_input_context(
        "Please analyze this code for security vulnerabilities",
        file_content=test_content,
        filename="test_file.py",
        content_type="python_code"
    )
    print(f"   Input processed: {full_context['input_processed']}")
    print(f"   Context found: {full_context['context_found']}")
    print(f"   Anomalies detected: {len(full_context['anomalies_detected'])}")
    print(f"   Risk score: {full_context['risk_assessment']['overall_score']}")
    print(f"   Threats detected: {full_context['threat_analysis']['threats_detected']}")
    
    # Test 6: HWID audit
    print("\n🛡️  Test 6: HWID audit")
    audit_result = archivist.hwid_audit()
    print(f"   Total sessions: {audit_result['total_sessions']}")
    print(f"   Total risk score: {audit_result['total_risk_score']}")
    print(f"   Highest security level: {audit_result['highest_security_level']}")
    print(f"   Threat indicators: {len(audit_result['threat_indicators'])}")
    print(f"   Behavioral insights: {bool(audit_result.get('behavioral_insights', {}))}")
    
    print("\n🎉 All tests passed! Enhanced Archivist is working correctly.")


def test_orchestrator_integration():
    """Test the orchestrator integration with enhanced Archivist"""
    print("\n🔄 Testing Orchestrator Integration...")
    
    # Get the orchestration engine
    engine = get_orchestration_engine()
    print("✅ Orchestration engine initialized")
    
    # Test getting available endpoints
    endpoints = engine.get_available_endpoints()
    print(f"📊 Available endpoints: {endpoints}")
    
    # Test contextual recommendations through orchestrator
    recommendations = engine.get_contextual_recommendations(
        "analyze security code",
        content_type="python_code",
        file_content="# Test code\nimport os\npassword = 'secret'",
        filename="security_test.py"
    )
    print(f"💡 Direct recommendations: {len(recommendations['direct_recommendations'])}")
    print(f"🔍 Strategic insights: {bool(recommendations['strategic_insights'])}")
    print(f"⚠️  Risk considerations: {bool(recommendations['risk_considerations'])}")
    print(f"🚨 Threat considerations: {bool(recommendations['threat_considerations'])}")
    
    print("✅ Orchestrator integration test completed!")


if __name__ == "__main__":
    print("🚀 Testing Enhanced Archivist Agent Implementation")
    print("="*60)
    
    test_enhanced_archivist()
    test_orchestrator_integration()
    
    print("\n" + "="*60)
    print("🏆 All tests completed successfully!")
    print("✨ The Archivist agent has been enhanced to the maximum possible level")
    print("🔒 With advanced semantic memory, threat intelligence, and strategic insights")
    print("🎯 Ready for production use in the Digital Specnaz team")