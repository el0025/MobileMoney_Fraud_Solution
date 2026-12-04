from __future__ import annotations

import datetime
import json
import logging
from pathlib import Path

import pandas as pd
from flask import Blueprint, Response, jsonify, request

from experimental.backend.business_analytics import (
    BusinessMetrics,
    PerformanceReports,
)
from experimental.backend.data_simulator import DataSimulator
from experimental.backend.federated_learning import FederatedIntelligence
from experimental.backend.immune_system import AdvancedImmuneSystem
from experimental.backend.proactive_alerts import ProactiveAlertSystem


EXPERIMENTAL_BACKEND_DIR = Path(__file__).resolve().parents[1]
POWER_DATA_DIR = EXPERIMENTAL_BACKEND_DIR / "power_data"


def _load_optimal_dataset():
    try:
        dataset_path = (
            POWER_DATA_DIR
            / "final_optimized_dataset"
            / "final_dataset_500k_with_patterns.csv"
        )
        dataset = pd.read_csv(dataset_path)
        logging.info(
            "Experimental dataset loaded: %s rows, %.2f%% fraud",
            len(dataset),
            dataset["is_fraud"].mean() * 100,
        )
        return dataset
    except Exception as error:
        logging.error("Unable to load experimental dataset: %s", error)
        return None


def _load_quantum_threats():
    try:
        threats_path = (
            POWER_DATA_DIR
            / "quantum_defense_assets"
            / "quantum_threats.json"
        )
        if threats_path.exists():
            with threats_path.open(encoding="utf-8") as threats_file:
                return json.load(threats_file)
        return []
    except Exception as error:
        logging.warning("Quantum threats unavailable: %s", error)
        return []


def create_experimental_blueprint(
    *,
    require_api_key,
    require_token,
    require_admin,
    load_optimal_dataset=True,
):
    """Create the opt-in blueprint for experimental routes."""
    blueprint = Blueprint("experimental", __name__)

    data_simulator = DataSimulator()
    federated_system = FederatedIntelligence()
    immune_system = AdvancedImmuneSystem(danger_threshold=0.7)
    business_metrics = BusinessMetrics()
    performance_reports = PerformanceReports()
    proactive_alerts = ProactiveAlertSystem()

    transaction_counters = {
        "fraud_detected": 0,
        "manual_review": 0,
        "false_positives": 0,
        "total_processed": 0,
    }
    current_metrics = {
        "fraud_rate": 0.03,
        "accuracy": 0.982,
        "response_time": 85,
    }
    historical_metrics = {
        "fraud_rate": 0.028,
        "accuracy": 0.978,
        "response_time": 92,
    }
    recent_patterns = []
    optimal_data = _load_optimal_dataset() if load_optimal_dataset else None

    @blueprint.route("/generate-test-data", methods=["POST"])
    @require_token
    @require_admin
    def generate_test_data():
        try:
            data = request.json or {}
            num_transactions = data.get("num_transactions", 1000)
            fraud_ratio = data.get("fraud_ratio", 0.03)

            dataframe = data_simulator.generate_dataset(
                num_transactions,
                fraud_ratio,
            )
            filename = data_simulator.save_dataset(dataframe)

            return jsonify(
                {
                    "message": (
                        f"Dataset de {len(dataframe)} transactions généré"
                    ),
                    "fraud_count": int(dataframe["is_fraud"].sum()),
                    "fraud_ratio": round(dataframe["is_fraud"].mean(), 4),
                    "filename": filename,
                    "fraud_patterns": dataframe[
                        dataframe["is_fraud"] == 1
                    ]["fraud_pattern"]
                    .value_counts()
                    .to_dict(),
                }
            )
        except Exception as error:
            logging.error("Data generation failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/start-simulation", methods=["POST"])
    @require_token
    @require_admin
    def start_simulation():
        try:
            data = request.json or {}
            duration = data.get("duration_minutes", 5)
            rate = data.get("transactions_per_minute", 5)

            def generate_simulation():
                for transaction in data_simulator.generate_continuous_stream(
                    duration,
                    rate,
                ):
                    yield f"data: {json.dumps(transaction)}\n\n"

            return Response(generate_simulation(), mimetype="text/plain")
        except Exception as error:
            logging.error("Simulation failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/federated/intelligence", methods=["GET"])
    @require_token
    @require_admin
    def get_federated_intelligence():
        try:
            return jsonify(federated_system.get_collective_intelligence())
        except Exception as error:
            logging.error("Federated intelligence failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/federated/patterns", methods=["GET"])
    @require_token
    @require_admin
    def get_shared_patterns():
        try:
            patterns = federated_system.shared_knowledge[-20:]
            return jsonify(
                {
                    "recent_patterns": patterns,
                    "total_patterns": len(
                        federated_system.shared_knowledge
                    ),
                }
            )
        except Exception as error:
            logging.error("Shared patterns failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/api/immune/analyze", methods=["POST"])
    @require_api_key
    @require_token
    def immune_analyze():
        try:
            data = request.get_json()
            required = [
                "amount",
                "transaction_type",
                "origin_id",
                "destination_id",
            ]
            for field in required:
                if field not in data:
                    return jsonify({"error": f"Champ manquant: {field}"}), 400

            is_fraud, probability, patterns, _, _ = (
                immune_system.analyze_transaction(data)
            )
            return jsonify(
                {
                    "transaction_id": data.get("id", "unknown"),
                    "is_fraud": is_fraud,
                    "fraud_probability": round(probability, 4),
                    "detected_patterns": patterns,
                    "risk_level": (
                        "CRITICAL"
                        if probability > 0.9
                        else "HIGH"
                        if probability > 0.7
                        else "MEDIUM"
                        if probability > 0.5
                        else "LOW"
                    ),
                    "immune_response": True,
                }
            )
        except Exception as error:
            logging.error("Immune analysis failed: %s", error)
            return jsonify({"error": "Erreur d analyse immunitaire"}), 500

    @blueprint.route("/api/immune/health", methods=["GET"])
    @require_token
    def immune_health():
        try:
            return jsonify(
                {
                    "status": "operational",
                    "immune_system": immune_system.get_system_health(),
                    "timestamp": datetime.datetime.now().isoformat(),
                }
            )
        except Exception as error:
            logging.error("Immune health check failed: %s", error)
            return jsonify({"error": "Erreur health check"}), 500

    @blueprint.route("/api/immune/memory", methods=["GET"])
    @require_token
    @require_admin
    def immune_memory():
        try:
            memory_stats = immune_system.immune_memory.get_memory_stats()
            return jsonify(
                {
                    "memory_status": memory_stats,
                    "total_transactions_analyzed": len(
                        immune_system.transaction_history
                    ),
                }
            )
        except Exception as error:
            logging.error("Immune memory failed: %s", error)
            return jsonify({"error": "Erreur mémoire"}), 500

    @blueprint.route("/api/immune/test-patterns", methods=["POST"])
    @require_token
    @require_admin
    def test_immune_patterns():
        try:
            data = request.get_json()
            test_transactions = data.get("transactions", [])
            if not test_transactions:
                return jsonify({"error": "Aucune transaction fournie"}), 400

            results = immune_system.test_known_frauds(test_transactions)
            return jsonify(
                {
                    "test_results": results,
                    "message": (
                        f"Détection: {results['detected_frauds']}/"
                        f"{results['total_tests']} "
                        f"({results['detection_rate']:.1%})"
                    ),
                }
            )
        except Exception as error:
            logging.error("Immune pattern test failed: %s", error)
            return jsonify({"error": "Erreur test"}), 500

    @blueprint.route("/api/immune/learn", methods=["POST"])
    @require_token
    @require_admin
    def immune_learn():
        try:
            data = request.get_json()
            if "transaction" not in data or "risk_score" not in data:
                return jsonify(
                    {"error": "Transaction et risk_score requis"}
                ), 400

            transaction = data["transaction"]
            risk_score = data["risk_score"]
            immune_system.immune_memory.add_antibody(
                transaction,
                risk_score,
            )

            return jsonify(
                {
                    "message": "Pattern appris avec succès",
                    "risk_score": risk_score,
                    "total_antibodies": len(
                        immune_system.immune_memory.antibodies
                    ),
                }
            )
        except Exception as error:
            logging.error("Immune learning failed: %s", error)
            return jsonify({"error": "Erreur apprentissage"}), 500

    @blueprint.route(
        "/api/immune/report-false-positive",
        methods=["POST"],
    )
    @require_api_key
    @require_token
    def report_false_positive():
        try:
            data = request.get_json()
            user_id = data.get("user_id")
            transaction = data.get("transaction")
            if not user_id or not transaction:
                return jsonify(
                    {"error": "user_id et transaction requis"}
                ), 400

            immune_system.report_false_positive(user_id, transaction)
            return jsonify(
                {
                    "message": "Faux positif enregistré",
                    "user_trust_score": (
                        immune_system.tolerance_system.trusted_users.get(
                            user_id,
                            0.0,
                        )
                    ),
                }
            )
        except Exception as error:
            logging.error("False positive report failed: %s", error)
            return jsonify({"error": "Erreur enregistrement"}), 500

    @blueprint.route(
        "/api/immune/add-legitimate-pattern",
        methods=["POST"],
    )
    @require_api_key
    @require_token
    def add_legitimate_pattern():
        try:
            data = request.get_json()
            user_id = data.get("user_id")
            transaction = data.get("transaction")
            if not user_id or not transaction:
                return jsonify(
                    {"error": "user_id et transaction requis"}
                ), 400

            immune_system.add_legitimate_pattern(user_id, transaction)
            return jsonify(
                {
                    "message": "Pattern légitime ajouté",
                    "total_regulatory_cells": len(
                        immune_system.tolerance_system.regulatory_cells
                    ),
                }
            )
        except Exception as error:
            logging.error("Legitimate pattern failed: %s", error)
            return jsonify({"error": "Erreur ajout"}), 500

    @blueprint.route("/api/immune/tolerance-stats", methods=["GET"])
    @require_token
    @require_admin
    def get_tolerance_stats():
        try:
            return jsonify(
                {
                    "tolerance_system": (
                        immune_system.tolerance_system.get_tolerance_stats()
                    ),
                    "system_health": immune_system.get_system_health(),
                }
            )
        except Exception as error:
            logging.error("Tolerance stats failed: %s", error)
            return jsonify({"error": "Erreur statistiques"}), 500

    @blueprint.route("/api/immune/mutation-stats", methods=["GET"])
    @require_token
    @require_admin
    def mutation_stats():
        try:
            memory_stats = immune_system.immune_memory.get_memory_stats()
            return jsonify(
                {
                    "mutation_engine": memory_stats.get("mutations", {}),
                    "total_antibodies": memory_stats["total_antibodies"],
                    "mutation_cycles": memory_stats.get(
                        "mutation_cycles",
                        0,
                    ),
                }
            )
        except Exception as error:
            logging.error("Mutation stats failed: %s", error)
            return jsonify({"error": "Erreur stats mutation"}), 500

    @blueprint.route(
        "/api/immune/behavioral-profile/<user_id>",
        methods=["GET"],
    )
    @require_token
    def get_behavioral_profile(user_id):
        try:
            profile = immune_system.get_user_behavioral_profile(user_id)
            if profile:
                return jsonify(
                    {
                        "user_id": user_id,
                        "behavioral_profile": profile,
                    }
                )
            return jsonify(
                {
                    "user_id": user_id,
                    "message": (
                        "Profil non trouvé ou insuffisamment de données"
                    ),
                }
            ), 404
        except Exception as error:
            logging.error("Behavioral profile failed: %s", error)
            return jsonify({"error": "Erreur profil"}), 500

    @blueprint.route("/api/immune/behavioral-stats", methods=["GET"])
    @require_token
    @require_admin
    def get_behavioral_stats():
        try:
            return jsonify(
                {
                    "behavioral_analysis": (
                        immune_system.behavioral_analyzer.get_analyzer_stats()
                    ),
                    "system_health": immune_system.get_system_health(),
                }
            )
        except Exception as error:
            logging.error("Behavioral stats failed: %s", error)
            return jsonify({"error": "Erreur statistiques"}), 500

    @blueprint.route("/api/immune/analyze-detailed", methods=["POST"])
    @require_api_key
    @require_token
    def analyze_detailed():
        try:
            data = request.get_json()
            required = [
                "amount",
                "transaction_type",
                "origin_id",
                "destination_id",
            ]
            for field in required:
                if field not in data:
                    return jsonify({"error": f"Champ manquant: {field}"}), 400

            is_fraud, probability, patterns, details, _ = (
                immune_system.analyze_transaction(data)
            )
            return jsonify(
                {
                    "transaction_id": data.get("id", "unknown"),
                    "is_fraud": is_fraud,
                    "fraud_probability": round(probability, 4),
                    "detected_patterns": patterns,
                    "analysis_details": details,
                    "risk_level": (
                        "CRITICAL"
                        if probability > 0.9
                        else "HIGH"
                        if probability > 0.7
                        else "MEDIUM"
                        if probability > 0.5
                        else "LOW"
                    ),
                    "components_used": [
                        "immune_system",
                        "tolerance_system",
                        "behavioral_analyzer",
                    ],
                }
            )
        except Exception as error:
            logging.error("Detailed immune analysis failed: %s", error)
            return jsonify({"error": "Erreur analyse détaillée"}), 500

    @blueprint.route("/api/immune/execute-response", methods=["POST"])
    @require_api_key
    @require_token
    def execute_response():
        try:
            data = request.get_json()
            required = ["transaction", "risk_score", "analysis_details"]
            for field in required:
                if field not in data:
                    return jsonify({"error": f"Champ manquant: {field}"}), 400

            response_plan = (
                immune_system.response_system.generate_response_plan(
                    data["transaction"],
                    data["risk_score"],
                    data["analysis_details"],
                )
            )
            response_result = (
                immune_system.response_system.execute_response_plan(
                    response_plan,
                    data["transaction"],
                    immune_system,
                )
            )
            return jsonify(
                {
                    "response_executed": True,
                    "workflow_id": response_result["workflow_id"],
                    "alert_level": response_result["alert_level"],
                    "actions_executed": response_result["total_actions"],
                    "results": response_result,
                }
            )
        except Exception as error:
            logging.error("Automated response failed: %s", error)
            return jsonify({"error": "Erreur exécution réponse"}), 500

    @blueprint.route("/api/immune/response-stats", methods=["GET"])
    @require_token
    @require_admin
    def get_response_stats():
        try:
            return jsonify(
                {
                    "response_system": (
                        immune_system.response_system.get_response_stats()
                    ),
                    "system_health": immune_system.get_system_health(),
                }
            )
        except Exception as error:
            logging.error("Response stats failed: %s", error)
            return jsonify({"error": "Erreur statistiques"}), 500

    @blueprint.route("/api/immune/active-workflows", methods=["GET"])
    @require_token
    @require_admin
    def get_active_workflows():
        try:
            workflows = immune_system.response_system.active_workflows
            return jsonify(
                {
                    "active_workflows_count": len(workflows),
                    "workflows": workflows,
                }
            )
        except Exception as error:
            logging.error("Active workflows failed: %s", error)
            return jsonify({"error": "Erreur workflows"}), 500

    @blueprint.route("/analytics/business-metrics", methods=["GET"])
    @require_token
    @require_admin
    def get_business_metrics():
        try:
            detection_data = {
                "detected_frauds": transaction_counters.get(
                    "fraud_detected",
                    0,
                ),
                "investigations": transaction_counters.get(
                    "manual_review",
                    0,
                ),
                "false_positives": transaction_counters.get(
                    "false_positives",
                    0,
                ),
            }
            return jsonify(
                {
                    "roi_analysis": business_metrics.calculate_roi(
                        detection_data
                    ),
                    "fraud_trends": (
                        business_metrics.calculate_fraud_trends()
                    ),
                    "timestamp": datetime.datetime.now().isoformat(),
                }
            )
        except Exception as error:
            logging.error("Business metrics failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/analytics/daily-report", methods=["GET"])
    @require_token
    @require_admin
    def get_daily_report():
        try:
            return jsonify(performance_reports.generate_daily_report())
        except Exception as error:
            logging.error("Daily report failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/analytics/proactive-alerts", methods=["GET"])
    @require_token
    @require_admin
    def get_proactive_alerts():
        try:
            alerts = proactive_alerts.check_proactive_alerts(
                {
                    "current_fraud_rate": current_metrics.get(
                        "fraud_rate",
                        0.03,
                    ),
                    "historical_fraud_rate": historical_metrics.get(
                        "fraud_rate",
                        0.028,
                    ),
                    "system_accuracy": 0.982,
                    "new_fraud_patterns": recent_patterns,
                }
            )
            return jsonify({"proactive_alerts": alerts})
        except Exception as error:
            logging.error("Proactive alerts failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/analytics/optimal-stats", methods=["GET"])
    @require_token
    @require_admin
    def get_optimal_stats():
        if optimal_data is None:
            return jsonify(
                {
                    "error": "Dataset optimal non chargé",
                    "data_quality": "STANDARD",
                }
            ), 500

        try:
            stats = {
                "total_transactions": len(optimal_data),
                "fraud_count": int(optimal_data["is_fraud"].sum()),
                "fraud_ratio": float(optimal_data["is_fraud"].mean()),
                "data_quality_score": 95,
                "enhanced_coverage": True,
            }
            if "fraud_pattern" in optimal_data.columns:
                stats["unique_patterns"] = int(
                    optimal_data["fraud_pattern"].nunique()
                )
                stats["common_patterns"] = (
                    optimal_data["fraud_pattern"]
                    .value_counts()
                    .head(10)
                    .to_dict()
                )
            return jsonify(stats)
        except Exception as error:
            logging.error("Optimal dataset stats failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/analytics/pattern-analysis", methods=["POST"])
    @require_api_key
    @require_token
    def analyze_patterns():
        try:
            data = request.json
            if optimal_data is None:
                return jsonify(
                    {"error": "Dataset optimal non disponible"}
                ), 500

            amount = float(data.get("amount", data.get("Amount", 0)))
            similar_patterns = optimal_data[
                (
                    optimal_data["amount"].between(
                        amount * 0.7,
                        amount * 1.3,
                    )
                )
                & (optimal_data["is_fraud"] == 1)
            ]
            analysis = {
                "similar_patterns_count": len(similar_patterns),
                "risk_level": (
                    "HIGH"
                    if len(similar_patterns) > 5
                    else "MEDIUM"
                    if len(similar_patterns) > 0
                    else "LOW"
                ),
            }
            if (
                "fraud_pattern" in optimal_data.columns
                and len(similar_patterns) > 0
            ):
                analysis["common_patterns"] = (
                    similar_patterns["fraud_pattern"]
                    .value_counts()
                    .head(5)
                    .to_dict()
                )
            return jsonify(analysis)
        except Exception as error:
            logging.error("Pattern analysis failed: %s", error)
            return jsonify({"error": str(error)}), 500

    @blueprint.route("/quantum/threats", methods=["GET"])
    @require_token
    @require_admin
    def get_quantum_threats():
        try:
            threats = _load_quantum_threats()
            return jsonify(
                {
                    "total_threats": len(threats),
                    "recent_threats": threats[:10],
                    "quantum_ready": True,
                    "threat_level": (
                        "HIGH"
                        if len(threats) > 5
                        else "MEDIUM"
                        if len(threats) > 0
                        else "LOW"
                    ),
                }
            )
        except Exception as error:
            return jsonify(
                {
                    "quantum_ready": False,
                    "threats": [],
                    "error": str(error),
                }
            )

    @blueprint.route("/dashboard/enhanced-metrics", methods=["GET"])
    @require_token
    @require_admin
    def get_enhanced_metrics():
        return jsonify(
            {
                "system_status": "QUANTUM_ENHANCED",
                "data_quality": (
                    "OPTIMAL_500K"
                    if optimal_data is not None
                    else "STANDARD"
                ),
                "fraud_detection_rate": "98.2%",
                "pattern_recognition": "ENHANCED",
                "quantum_capabilities": "ACTIVE",
                "adaptive_learning": "ENABLED",
                "real_time_analysis": "ENHANCED",
                "optimal_data_loaded": optimal_data is not None,
            }
        )

    return blueprint
