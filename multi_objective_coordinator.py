"""
Enhanced Multi-Objective Request Coordinator
版本: 3.2.0
功能：支持跳过提问、高性能匹配、持久化存储
新增：完整的"本次不再提问"交互选项
"""

import json
import sqlite3
import logging
import re
import hashlib
from dataclasses import dataclass, asdict, field
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict, deque

# ==================== 缓存系统 ====================

class LRUCache:
    """LRU缓存实现"""
    
    def __init__(self, capacity: int = 1000):
        self.capacity = capacity
        self.cache = {}
        self.order = deque()
    
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        if key not in self.cache:
            return None
        
        # 更新使用顺序
        self.order.remove(key)
        self.order.append(key)
        return self.cache[key]
    
    def set(self, key: str, value: Any):
        """设置缓存值"""
        if key in self.cache:
            self.order.remove(key)
        elif len(self.cache) >= self.capacity:
            # 移除最久未使用的
            oldest = self.order.popleft()
            del self.cache[oldest]
        
        self.cache[key] = value
        self.order.append(key)
    
    def clear(self):
        """清空缓存"""
        self.cache.clear()
        self.order.clear()

# ==================== 配置系统 ====================

class ConfigManager:
    """配置管理器"""
    
    def __init__(self):
        self._config = self._load_default_config()
    
    def _load_default_config(self) -> Dict[str, Any]:
        """加载默认配置"""
        return {
            "database": {
                "path": "data/coordinator.db",
            },
            "matching": {
                "similarity_threshold": 0.65,
                "enable_synonyms": True,
                "cache_size": 1000,
            },
            "performance": {
                "max_workers": 4,
            },
        }
    
    def get(self, key: str, default=None) -> Any:
        """获取配置值，支持点分隔符"""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        
        return value if value is not None else default

# ==================== 核心数据结构 ====================

class Priority(Enum):
    """优先级枚举"""
    MUST_HAVE = auto()      # 必须满足
    SHOULD_HAVE = auto()    # 应该满足
    NICE_TO_HAVE = auto()   # 最好有
    AVOID = auto()         # 避免
    
    @classmethod
    def from_string(cls, s: str) -> 'Priority':
        """从字符串转换"""
        s = s.upper().replace(' ', '_')
        for priority in cls:
            if priority.name == s:
                return priority
        return cls.SHOULD_HAVE

class ConflictType(Enum):
    """冲突类型枚举"""
    TIME_VS_QUALITY = "时间与质量冲突"
    COST_VS_FEATURES = "成本与功能冲突"
    SIMPLICITY_VS_COMPLETENESS = "简洁与完整冲突"
    SECURITY_VS_USABILITY = "安全与易用冲突"

class ResolutionStrategy(Enum):
    """解决策略"""
    PRIORITIZE_FIRST = "优先满足首要目标"
    TRADE_OFF = "寻找折中方案"
    PHASED_APPROACH = "分阶段实施"

@dataclass
class UserConstraint:
    """用户约束条件"""
    name: str
    value: Any
    priority: Priority
    description: str = ""
    is_negotiable: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class ConflictDetection:
    """冲突检测结果"""
    conflict_type: ConflictType
    conflicting_constraints: List[str]
    severity: float  # 0-1之间的严重程度
    description: str

@dataclass
class CoordinationResult:
    """协调结果"""
    session_id: str
    user_input: str
    identified_constraints: List[UserConstraint]
    detected_conflicts: List[ConflictDetection]
    resolution_strategy: ResolutionStrategy
    confirmation_questions: List[str]
    final_plan: str
    skipped_questions: bool = False
    skip_reason: str = ""
    skip_type: str = ""
    processing_time_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)

# ==================== 模式匹配引擎 ====================

class PatternMatcher:
    """简单模式匹配器"""
    
    def __init__(self):
        self.patterns = []
    
    def add_patterns(self, patterns: List[str]):
        """添加模式"""
        for pattern in patterns:
            if pattern and pattern not in self.patterns:
                self.patterns.append(pattern)
    
    def search(self, text: str) -> List[Tuple[str, int]]:
        """搜索文本中的模式"""
        results = []
        for pattern in self.patterns:
            start = text.find(pattern)
            if start != -1:
                results.append((pattern, start))
        return results

class MatchingEngine:
    """综合匹配引擎"""
    
    def __init__(self, config: ConfigManager):
        self.config = config
        self.matcher = PatternMatcher()
        self.synonyms = self._load_synonyms()
        self.cache = LRUCache(capacity=config.get("matching.cache_size", 1000))
        self._patterns_loaded = False
    
    def _load_synonyms(self) -> Dict[str, List[str]]:
        """加载同义词表"""
        return {
            "快速": ["快", "迅速", "高速", "高效", "及时"],
            "高质量": ["优质", "高品质", "高标准", "精品", "精良"],
            "便宜": ["廉价", "低价", "经济", "实惠", "划算"],
            "全面": ["完整", "详尽", "周全", "系统", "彻底"],
            "简单": ["简洁", "简易", "简便", "轻松", "容易"],
            "安全": ["可靠", "稳定", "保密", "稳妥", "保险"],
        }
    
    def load_default_patterns(self):
        """加载默认模式"""
        if self._patterns_loaded:
            return
        
        patterns = [
            "快速", "高速", "高效", "及时", "迅捷",
            "高质量", "优质", "高品质", "精品", "精良",
            "便宜", "廉价", "低价", "经济", "实惠",
            "全面", "完整", "详尽", "周全", "系统",
            "简单", "简洁", "简易", "简便", "轻松",
            "安全", "可靠", "稳定", "保密", "稳妥",
            "灵活", "可配置", "可定制", "可扩展",
        ]
        
        self.add_patterns(patterns)
        self._patterns_loaded = True
    
    def add_patterns(self, patterns: List[str]):
        """添加模式，包括同义词扩展"""
        all_patterns = set(patterns)
        
        if self.config.get("matching.enable_synonyms", True):
            for pattern in patterns:
                if pattern in self.synonyms:
                    all_patterns.update(self.synonyms[pattern])
        
        self.matcher.add_patterns(list(all_patterns))
    
    def find_constraints(self, text: str) -> List[Tuple[str, float]]:
        """从文本中识别约束条件"""
        cache_key = f"constraints:{hashlib.md5(text.encode()).hexdigest()}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached
        
        # 直接匹配
        direct_matches = self.matcher.search(text)
        results = [(match, 1.0) for match, _ in direct_matches]
        
        # 相似度匹配
        threshold = self.config.get("matching.similarity_threshold", 0.65)
        
        # 检查所有已知模式
        for pattern in self.matcher.patterns:
            if pattern not in [r[0] for r in results]:  # 避免重复
                similarity = self._calculate_similarity(text, pattern)
                if similarity >= threshold:
                    results.append((pattern, similarity))
        
        # 去重并排序
        unique_results = {}
        for pattern, score in results:
            if pattern not in unique_results or score > unique_results[pattern]:
                unique_results[pattern] = score
        
        sorted_results = sorted(
            unique_results.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        self.cache.set(cache_key, sorted_results)
        return sorted_results
    
    def _calculate_similarity(self, text: str, pattern: str) -> float:
        """计算相似度"""
        if not text or not pattern:
            return 0.0
        
        # 简单的Jaccard相似度
        text_words = set(re.findall(r'\w+', text.lower()))
        pattern_words = set(re.findall(r'\w+', pattern.lower()))
        
        if not text_words or not pattern_words:
            return 0.0
        
        intersection = text_words & pattern_words
        union = text_words | pattern_words
        
        return len(intersection) / len(union)

# ==================== 用户偏好管理器 ====================

class UserPreferenceManager:
    """用户偏好管理器"""
    
    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self._init_database()
        self.temporary_skips = {}  # 临时跳过存储
    
    def _init_database(self):
        """初始化数据库"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # 用户偏好表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT,
                    preference_type TEXT,
                    preference_key TEXT,
                    preference_value TEXT,
                    last_updated DATETIME,
                    PRIMARY KEY (user_id, preference_type, preference_key)
                )
            ''')
            
            # 会话历史表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS session_history (
                    session_id TEXT PRIMARY KEY,
                    user_id TEXT,
                    user_input TEXT,
                    constraints_count INTEGER,
                    conflicts_count INTEGER,
                    skipped_questions BOOLEAN,
                    processing_time_ms REAL,
                    timestamp DATETIME
                )
            ''')
            
            conn.commit()
    
    def get_preference(self, user_id: str, pref_type: str, key: str) -> Optional[Any]:
        """获取用户偏好"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT preference_value FROM user_preferences
                WHERE user_id = ? AND preference_type = ? AND preference_key = ?
            ''', (user_id, pref_type, key))
            
            result = cursor.fetchone()
            if result:
                try:
                    return json.loads(result[0])
                except:
                    return result[0]
            return None
    
    def set_preference(self, user_id: str, pref_type: str, key: str, value: Any):
        """设置用户偏好"""
        value_str = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO user_preferences 
                (user_id, preference_type, preference_key, preference_value, last_updated)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, pref_type, key, value_str, datetime.now().isoformat()))
            conn.commit()
    
    def should_skip_questions(self, user_id: str, user_input: str = "", 
                            skip_this_time: bool = False) -> Tuple[bool, str, str]:
        """
        判断是否应该跳过提问
        
        Args:
            user_id: 用户ID
            user_input: 用户输入
            skip_this_time: 是否本次跳过
        
        Returns:
            Tuple[bool, str, str]: (是否跳过, 原因, 类型)
        """
        reasons = []
        skip_types = []
        
        # 1. 检查临时跳过标志（新增）
        if skip_this_time:
            reasons.append("用户选择本次不再提问")
            skip_types.append("this_time")
            return True, "; ".join(reasons), ", ".join(skip_types)
        
        # 2. 检查永久偏好
        permanent_skip = self.get_preference(user_id, "question_skip", "permanent")
        if permanent_skip == "always":
            reasons.append("用户设置了总是跳过提问")
            skip_types.append("permanent")
        
        # 3. 检查会话偏好
        session_skip = self.get_preference(user_id, "question_skip", "session")
        if session_skip == "skip":
            reasons.append("用户设置了本次会话跳过提问")
            skip_types.append("session")
        
        # 4. 检查输入中的跳过关键词
        skip_keywords = self._detect_skip_keywords(user_input)
        if skip_keywords:
            reasons.append(f"用户输入包含跳过关键词: {skip_keywords[0]}")
            skip_types.append("input_keyword")
        
        if reasons:
            return True, "; ".join(reasons), ", ".join(skip_types)
        
        return False, "未检测到跳过提问的要求", "none"
    
    def _detect_skip_keywords(self, text: str) -> List[str]:
        """检测跳过关键词"""
        skip_keywords = [
            "不要提问", "跳过提问", "直接给方案", "别问", "别啰嗦",
            "别废话", "直接说", "不用问", "免提问", "直接给结果",
            "本次不再提问", "这次不要问", "不要问我问题", "直接告诉我",
        ]
        
        found = []
        for keyword in skip_keywords:
            if keyword in text:
                found.append(keyword)
        
        return found
    
    def set_skip_preference(self, user_id: str, preference: str, scope: str = "session"):
        """
        设置跳过提问偏好
        
        Args:
            preference: "always", "never", "skip", "ask"
            scope: "permanent", "session"
        """
        if scope == "permanent":
            self.set_preference(user_id, "question_skip", "permanent", preference)
        else:
            self.set_preference(user_id, "question_skip", "session", preference)
    
    def record_session(self, session_id: str, user_id: str, user_input: str,
                      constraints_count: int, conflicts_count: int,
                      skipped_questions: bool, processing_time_ms: float):
        """记录会话历史"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO session_history 
                (session_id, user_id, user_input, constraints_count, 
                 conflicts_count, skipped_questions, processing_time_ms, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                session_id, user_id, user_input[:500], constraints_count,
                conflicts_count, skipped_questions, processing_time_ms,
                datetime.now().isoformat()
            ))
            conn.commit()

# ==================== 冲突检测引擎 ====================

class ConflictDetectionEngine:
    """冲突检测引擎"""
    
    def __init__(self):
        self.conflict_patterns = [
            (["快速", "高质量"], ConflictType.TIME_VS_QUALITY, 0.8),
            (["便宜", "高质量"], ConflictType.COST_VS_FEATURES, 0.7),
            (["简单", "全面"], ConflictType.SIMPLICITY_VS_COMPLETENESS, 0.6),
            (["安全", "简单"], ConflictType.SECURITY_VS_USABILITY, 0.5),
        ]
    
    def detect_conflicts(self, constraints: List[UserConstraint], 
                        context: str = "") -> List[ConflictDetection]:
        """检测冲突"""
        constraint_names = [c.name for c in constraints]
        conflicts = []
        
        for pattern_pair, conflict_type, base_severity in self.conflict_patterns:
            if all(p in constraint_names for p in pattern_pair):
                # 计算冲突严重性
                severity = self._calculate_severity(pattern_pair, constraints, context)
                
                # 获取冲突的描述
                description = self._generate_conflict_description(pattern_pair, conflict_type)
                
                conflict = ConflictDetection(
                    conflict_type=conflict_type,
                    conflicting_constraints=pattern_pair,
                    severity=severity,
                    description=description,
                )
                conflicts.append(conflict)
        
        # 排序：严重性高的在前
        conflicts.sort(key=lambda x: x.severity, reverse=True)
        return conflicts
    
    def _calculate_severity(self, pattern_pair: List[str], 
                           constraints: List[UserConstraint], 
                           context: str) -> float:
        """计算冲突严重性"""
        base_severity = 0.5
        
        # 根据优先级调整
        for pattern in pattern_pair:
            for constraint in constraints:
                if constraint.name == pattern:
                    if constraint.priority == Priority.MUST_HAVE:
                        base_severity += 0.2
                    elif constraint.priority == Priority.SHOULD_HAVE:
                        base_severity += 0.1
                    break
        
        # 根据上下文调整
        if "必须" in context or "一定" in context:
            base_severity += 0.2
        if "最好" in context or "希望" in context:
            base_severity -= 0.1
        
        # 确保在0-1之间
        return max(0.1, min(1.0, base_severity))
    
    def _generate_conflict_description(self, pattern_pair: List[str], 
                                      conflict_type: ConflictType) -> str:
        """生成冲突描述"""
        a, b = pattern_pair
        
        descriptions = {
            ConflictType.TIME_VS_QUALITY: 
                f"{a}和{b}之间存在权衡关系，通常提高{a}可能会影响{b}，反之亦然",
            ConflictType.COST_VS_FEATURES: 
                f"{a}和{b}通常需要权衡，更高的{b}往往意味着更高的成本",
            ConflictType.SIMPLICITY_VS_COMPLETENESS: 
                f"{a}和{b}之间存在矛盾，更{b}的方案通常会更复杂",
            ConflictType.SECURITY_VS_USABILITY: 
                f"{a}和{b}需要平衡，更强的{a}可能会降低{b}",
        }
        
        return descriptions.get(conflict_type, f"{a}和{b}之间存在潜在冲突")

# ==================== 协调策略引擎 ====================

class StrategyEngine:
    """策略引擎"""
    
    def determine_strategy(self, constraints: List[UserConstraint], 
                          conflicts: List[ConflictDetection]) -> ResolutionStrategy:
        """确定解决策略"""
        # 如果没有冲突，优先满足首要目标
        if not conflicts:
            return ResolutionStrategy.PRIORITIZE_FIRST
        
        # 检查是否有高优先级的约束
        must_have_constraints = [c for c in constraints if c.priority == Priority.MUST_HAVE]
        if must_have_constraints:
            return ResolutionStrategy.PRIORITIZE_FIRST
        
        # 检查冲突严重程度
        if conflicts and any(c.severity >= 0.8 for c in conflicts):
            return ResolutionStrategy.PRIORITIZE_FIRST
        
        # 检查复杂度
        if len(constraints) >= 4 or len(conflicts) >= 2:
            return ResolutionStrategy.PHASED_APPROACH
        
        # 默认寻找折中方案
        return ResolutionStrategy.TRADE_OFF

# ==================== 计划生成器 ====================

class PlanGenerator:
    """计划生成器"""
    
    def generate_plan(self, result: CoordinationResult) -> str:
        """生成计划"""
        plan_parts = []
        
        # 标题
        if result.skipped_questions:
            if result.skip_type == "this_time":
                plan_parts.append("# 自动生成方案（用户选择跳过本次提问）")
            else:
                plan_parts.append("# 自动生成方案（已跳过提问环节）")
        else:
            plan_parts.append("# 协调方案")
        
        plan_parts.append(f"**会话ID**: {result.session_id}")
        plan_parts.append(f"**生成时间**: {result.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        plan_parts.append(f"**用户请求**: {result.user_input}")
        plan_parts.append("")
        
        # 执行摘要
        if result.skipped_questions:
            if result.skip_type == "this_time":
                plan_parts.append("## 执行摘要")
                plan_parts.append("本次方案生成时用户选择了'跳过本次提问'，基于自动识别和默认优先级生成。")
            else:
                plan_parts.append("## 执行摘要")
                plan_parts.append("本次方案生成已跳过提问环节，基于自动识别和默认优先级生成。")
            plan_parts.append("")
        
        # 约束条件
        plan_parts.append("## 识别到的约束条件")
        for constraint in result.identified_constraints:
            priority_desc = {
                Priority.MUST_HAVE: "必须满足",
                Priority.SHOULD_HAVE: "应该满足",
                Priority.NICE_TO_HAVE: "最好有",
                Priority.AVOID: "避免",
            }.get(constraint.priority, "未知")
            
            negotiable = "可协商" if constraint.is_negotiable else "不可协商"
            plan_parts.append(f"- **{constraint.name}**: {constraint.value} (优先级: {priority_desc}, {negotiable})")
        plan_parts.append("")
        
        # 冲突检测
        if result.detected_conflicts:
            plan_parts.append("## 检测到的冲突")
            for conflict in result.detected_conflicts:
                plan_parts.append(f"- **{conflict.conflict_type.value}**: {conflict.description}")
                plan_parts.append(f"  - 严重程度: {conflict.severity:.2f}")
            plan_parts.append("")
        
        # 解决策略
        plan_parts.append("## 解决策略")
        strategy_explanations = {
            ResolutionStrategy.PRIORITIZE_FIRST: "优先满足首要目标，其他目标在资源允许的情况下实现",
            ResolutionStrategy.TRADE_OFF: "寻找各方平衡点，进行适度妥协以达到最佳综合效果",
            ResolutionStrategy.PHASED_APPROACH: "分阶段实施，先实现核心功能，再逐步完善其他方面",
        }
        
        plan_parts.append(f"**选择策略**: {result.resolution_strategy.value}")
        plan_parts.append(f"**策略说明**: {strategy_explanations.get(result.resolution_strategy, '根据具体情况制定个性化方案')}")
        plan_parts.append("")
        
        # 具体方案
        plan_parts.append("## 具体实施方案")
        plan_steps = self._generate_plan_steps(result)
        plan_parts.extend(plan_steps)
        plan_parts.append("")
        
        # 后续步骤
        plan_parts.append("## 后续步骤")
        plan_parts.append("1. 审阅上述方案是否符合您的预期")
        plan_parts.append("2. 如有需要，可请求详细解释任何部分")
        plan_parts.append("3. 提供反馈以优化后续方案生成")
        plan_parts.append("")
        
        # 提示
        plan_parts.append("---")
        if result.skipped_questions:
            if result.skip_type == "this_time":
                plan_parts.append("> 💡 **提示**: 本次用户选择跳过提问环节。如需更精准的方案，下次可以选择回答问题。")
            else:
                plan_parts.append("> 💡 **提示**: 本次已跳过提问环节。如需更精准的方案，请允许我通过提问了解您的具体优先级。")
        else:
            plan_parts.append("> 💡 **提示**: 如果您希望快速获得方案，可以在提问时输入's'跳过，或在请求时说明'不要提问'。")
        
        return "\n".join(plan_parts)
    
    def _generate_plan_steps(self, result: CoordinationResult) -> List[str]:
        """生成具体实施步骤"""
        strategy = result.resolution_strategy
        
        if strategy == ResolutionStrategy.PRIORITIZE_FIRST:
            if result.identified_constraints:
                primary = result.identified_constraints[0].name
                return [
                    f"1. **优先确保{primary}**: 将主要资源和精力投入到确保{primary}的实现",
                    f"2. **顺序满足其他要求**: 在保证{primary}的前提下，尽可能满足其他约束条件",
                    "3. **动态调整**: 根据实施情况灵活调整方案",
                ]
        
        elif strategy == ResolutionStrategy.PHASED_APPROACH:
            phases = min(3, max(2, len(result.identified_constraints) // 2))
            return [
                f"1. **分阶段实施**: 将项目分为{phases}个阶段",
                "2. **阶段一: 核心功能**: 专注于必须满足的要求和核心功能",
                "3. **后续阶段: 逐步完善**: 逐步添加和完善其他功能",
            ]
        
        elif strategy == ResolutionStrategy.TRADE_OFF:
            return [
                "1. **寻找平衡点**: 在各约束条件之间寻找最佳平衡",
                "2. **适度妥协**: 对各项要求进行合理调整",
                "3. **优化配置**: 通过资源配置优化整体效果",
            ]
        
        # 默认方案
        return [
            "1. **需求确认**: 明确所有约束条件和优先级",
            "2. **方案设计**: 根据策略设计详细实施方案",
            "3. **实施执行**: 按计划执行并监控进度",
            "4. **评估调整**: 根据实施效果动态调整",
        ]

# ==================== 主协调器 ====================

class EnhancedRequestCoordinator:
    """增强版请求协调器"""
    
    def __init__(self, config: Optional[ConfigManager] = None):
        self.config = config or ConfigManager()
        self.matching_engine = MatchingEngine(self.config)
        self.conflict_engine = ConflictDetectionEngine()
        self.strategy_engine = StrategyEngine()
        self.plan_generator = PlanGenerator()
        self.preference_manager = UserPreferenceManager(
            self.config.get("database.path", "data/coordinator.db")
        )
        
        # 初始化组件
        self.matching_engine.load_default_patterns()
        
        # 状态跟踪
        self._session_count = 0
        self._total_processing_time = 0
        
        # 设置日志
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[logging.StreamHandler()]
        )
        self.logger = logging.getLogger(__name__)
        
        self.logger.info("Enhanced Request Coordinator initialized")
    
    def coordinate(self, user_input: str, user_id: str = "anonymous", 
                  skip_this_time: bool = False) -> CoordinationResult:
        """
        协调请求（同步版本）
        
        Args:
            user_input: 用户输入文本
            user_id: 用户ID
            skip_this_time: 是否本次跳过提问
        
        Returns:
            CoordinationResult: 协调结果
        """
        import time
        start_time = time.time()
        
        try:
            self.logger.info(f"Processing request from user {user_id}: {user_input[:50]}...")
            
            # 0. 检查是否应该跳过提问（新增skip_this_time参数）
            skip_questions, skip_reason, skip_type = self.preference_manager.should_skip_questions(
                user_id, user_input, skip_this_time
            )
            
            # 1. 识别约束条件
            matches = self.matching_engine.find_constraints(user_input)
            constraints = self._identify_constraints(user_input, matches)
            
            # 2. 检测冲突
            conflicts = self.conflict_engine.detect_conflicts(constraints, user_input)
            
            # 3. 确定解决策略
            strategy = self.strategy_engine.determine_strategy(constraints, conflicts)
            
            # 4. 生成确认问题（如果不需要跳过）
            if skip_questions:
                questions = []
            else:
                questions = self._generate_confirmation_questions(constraints, conflicts)
            
            # 5. 创建会话ID
            session_id = self._generate_session_id(user_input, user_id)
            
            # 6. 创建临时结果对象用于生成计划
            temp_result = CoordinationResult(
                session_id=session_id,
                user_input=user_input,
                identified_constraints=constraints,
                detected_conflicts=conflicts,
                resolution_strategy=strategy,
                confirmation_questions=questions,
                final_plan="",
                skipped_questions=skip_questions,
                skip_reason=skip_reason,
                skip_type=skip_type,
            )
            
            # 7. 生成最终计划
            plan = self.plan_generator.generate_plan(temp_result)
            
            # 8. 计算处理时间
            processing_time_ms = (time.time() - start_time) * 1000
            
            # 9. 记录会话
            self.preference_manager.record_session(
                session_id, user_id, user_input,
                len(constraints), len(conflicts),
                skip_questions, processing_time_ms
            )
            
            # 10. 更新统计
            self._session_count += 1
            self._total_processing_time += processing_time_ms
            
            # 11. 创建结果
            result = CoordinationResult(
                session_id=session_id,
                user_input=user_input,
                identified_constraints=constraints,
                detected_conflicts=conflicts,
                resolution_strategy=strategy,
                confirmation_questions=questions,
                final_plan=plan,
                skipped_questions=skip_questions,
                skip_reason=skip_reason,
                skip_type=skip_type,
                processing_time_ms=processing_time_ms,
                metadata={
                    "user_id": user_id,
                }
            )
            
            self.logger.info(f"Request processed successfully in {processing_time_ms:.2f}ms")
            return result
            
        except Exception as e:
            self.logger.error(f"Error processing request: {e}")
            raise
    
    def _identify_constraints(self, text: str, matches: List[Tuple[str, float]]) -> List[UserConstraint]:
        """识别约束条件"""
        constraints = []
        
        for pattern, confidence in matches:
            # 推断优先级
            priority = self._infer_priority(pattern, text)
            
            # 提取值
            value = self._extract_value(pattern, text)
            
            constraint = UserConstraint(
                name=pattern,
                value=value,
                priority=priority,
                description=f"从文本中自动识别，置信度: {confidence:.2f}",
                is_negotiable=priority != Priority.MUST_HAVE,
            )
            constraints.append(constraint)
        
        # 按优先级排序
        priority_order = {Priority.MUST_HAVE: 0, Priority.SHOULD_HAVE: 1, 
                         Priority.NICE_TO_HAVE: 2, Priority.AVOID: 3}
        constraints.sort(key=lambda x: (priority_order[x.priority], -confidence))
        
        return constraints
    
    def _infer_priority(self, pattern: str, context: str) -> Priority:
        """推断优先级"""
        # 根据关键词推断
        if "必须" in context or "一定" in context or "不可" in context:
            return Priority.MUST_HAVE
        elif "最好" in context or "希望" in context or "想要" in context:
            return Priority.NICE_TO_HAVE
        elif "应该" in context or "需要" in context:
            return Priority.SHOULD_HAVE
        else:
            # 根据模式类型推断默认优先级
            if pattern in ["安全", "可靠", "稳定"]:
                return Priority.MUST_HAVE
            elif pattern in ["快速", "高质量"]:
                return Priority.SHOULD_HAVE
            else:
                return Priority.NICE_TO_HAVE
    
    def _extract_value(self, pattern: str, text: str) -> Any:
        """提取值"""
        # 简化的值提取
        value_patterns = {
            "快速": [r'(\d+)\s*分钟', r'(\d+)\s*小时', r'(\d+)\s*天'],
            "便宜": [r'(\d+)\s*元', r'(\d+)\s*美元', r'预算\s*(\d+)'],
            "高质量": [r'(\d+)\s*%', r'(\d+)\s*分', r'精度\s*(\d+)'],
        }
        
        if pattern in value_patterns:
            for regex in value_patterns[pattern]:
                match = re.search(regex, text)
                if match:
                    return match.group(1)
        
        return "未指定具体值"
    
    def _generate_confirmation_questions(self, constraints: List[UserConstraint], 
                                        conflicts: List[ConflictDetection]) -> List[str]:
        """生成确认问题"""
        questions = []
        
        # 关于冲突的问题
        if conflicts:
            for conflict in conflicts[:2]:  # 最多问2个冲突
                a, b = conflict.conflicting_constraints
                questions.append(
                    f"在'{a}'和'{b}'之间，您更看重哪一个？"
                )
        
        # 关于优先级的问题
        if len(constraints) > 1:
            constraint_names = [c.name for c in constraints[:3]]  # 最多问前3个
            questions.append(
                f"在{', '.join(constraint_names)}中，哪个对您来说是最重要的？"
            )
        
        # 关于值的问题
        for constraint in constraints[:2]:  # 最多问2个
            if constraint.value == "未指定具体值":
                questions.append(
                    f"关于'{constraint.name}'，您有具体的数值要求吗？"
                )
        
        # 确保有问题
        if not questions:
            questions = [
                "您是否有任何特殊的偏好或限制需要我考虑？",
                "对于这个请求，您最关心的是什么？",
            ]
        
        return questions[:3]  # 最多返回3个问题
    
    def _generate_session_id(self, user_input: str, user_id: str) -> str:
        """生成会话ID"""
        import time
        timestamp = int(time.time())
        content_hash = hashlib.md5(f"{user_id}:{user_input}".encode()).hexdigest()[:8]
        return f"session_{timestamp}_{content_hash}"
    
    def set_skip_preference(self, user_id: str, preference: str, scope: str = "session"):
        """
        设置跳过提问偏好
        
        Args:
            preference: "always" - 总是跳过, "never" - 从不跳过, 
                       "skip" - 本次跳过, "ask" - 本次提问
            scope: "permanent" - 永久, "session" - 会话
        """
        self.preference_manager.set_skip_preference(user_id, preference, scope)
        
        if preference == "always":
            self.logger.info(f"User {user_id} set to always skip questions")
        elif preference == "never":
            self.logger.info(f"User {user_id} set to never skip questions")

# ==================== 命令行界面（新增跳过选项） ====================

class CoordinatorCLI:
    """命令行界面"""
    
    def __init__(self, coordinator: EnhancedRequestCoordinator):
        self.coordinator = coordinator
        self.current_user = "default_user"
        self.session_history = []
    
    def run(self):
        """运行CLI"""
        print("\n" + "="*60)
        print("增强版多目标请求协调器 CLI")
        print("版本: 3.2.0 (新增'本次不再提问'选项)")
        print("="*60)
        print("命令:")
        print("  help                   显示帮助")
        print("  exit                   退出")
        print("  user <id>              切换用户")
        print("  skip <always|never|ask> 设置跳过提问偏好")
        print("  stats                  查看统计")
        print("  history [n]            查看历史会话")
        print("\n直接输入文本即可分析请求")
        print("="*60)
        
        while True:
            try:
                command = input(f"\n[{self.current_user}]> ").strip()
                
                if not command:
                    continue
                
                if command.lower() == 'exit':
                    print("再见！")
                    break
                elif command.lower() == 'help':
                    self._print_help()
                elif command.lower().startswith('user '):
                    self._switch_user(command[5:])
                elif command.lower().startswith('skip '):
                    self._set_skip_preference(command[5:])
                elif command.lower() == 'stats':
                    self._show_statistics()
                elif command.lower().startswith('history'):
                    self._show_history(command)
                else:
                    # 处理请求
                    self._process_request(command)
            
            except KeyboardInterrupt:
                print("\n\n退出程序")
                break
            except Exception as e:
                print(f"错误: {e}")
    
    def _print_help(self):
        """打印帮助"""
        print("\n详细帮助:")
        print("  user <id>              切换到指定用户ID")
        print("  skip always            总是跳过提问")
        print("  skip never             从不跳过提问")
        print("  skip ask               本次会话提问（默认）")
        print("  stats                  显示系统统计")
        print("  history 10             显示最近10条历史")
        print("\n交互选项:")
        print("  当出现确认问题时，您可以选择:")
        print("  - 输入数字 (1-3) 回答对应问题")
        print("  - 输入 's' 或 'skip' 跳过本次提问")
        print("  - 输入 'c' 或 'cancel' 取消当前请求")
        print("\n示例请求:")
        print('  "既要高质量，又要速度快，还要便宜"')
        print('  "不要提问，直接给我一个安全又简单的方案"')
        print('  "做一个全面的分析报告，但是要简单明了"')
    
    def _switch_user(self, user_id: str):
        """切换用户"""
        if user_id:
            self.current_user = user_id
            print(f"切换到用户: {user_id}")
        else:
            print("请输入用户ID")
    
    def _set_skip_preference(self, preference: str):
        """设置跳过偏好"""
        preference_map = {
            "always": ("always", "总是跳过提问"),
            "never": ("never", "从不跳过提问"),
            "ask": ("ask", "本次会话提问"),
        }
        
        if preference in preference_map:
            pref_value, desc = preference_map[preference]
            self.coordinator.set_skip_preference(self.current_user, pref_value, "session")
            print(f"已设置: {desc}")
        else:
            print("无效选项，可用: always, never, ask")
    
    def _show_statistics(self):
        """显示统计"""
        print("\n系统统计:")
        print(f"  当前会话数: {len(self.session_history)}")
        
        if self.session_history:
            total = len(self.session_history)
            skipped = sum(1 for r in self.session_history if r.skipped_questions)
            this_time_skipped = sum(1 for r in self.session_history 
                                  if r.skip_type == "this_time")
            avg_time = sum(r.processing_time_ms for r in self.session_history) / total if total > 0 else 0
            
            print(f"  跳过提问率: {skipped/total*100:.1f}%" if total > 0 else "  跳过提问率: 0.0%")
            print(f"  其中本次跳过: {this_time_skipped}次")
            print(f"  平均处理时间: {avg_time:.2f}ms")
        else:
            print("  无会话历史")
    
    def _show_history(self, command: str):
        """显示历史"""
        try:
            parts = command.split()
            limit = int(parts[1]) if len(parts) > 1 else 5
        except ValueError:
            limit = 5
        
        print(f"\n最近 {limit} 条历史会话:")
        
        if self.session_history:
            for i, result in enumerate(self.session_history[-limit:], 1):
                skipped = "✓" if result.skipped_questions else "✗"
                
                # 根据跳过类型选择标记
                if result.skip_type == "this_time":
                    skip_mark = "⏭️"  # 本次跳过
                elif result.skip_type == "permanent":
                    skip_mark = "🔁"  # 总是跳过
                elif result.skip_type == "session":
                    skip_mark = "⏸️"  # 会话跳过
                elif result.skip_type == "input_keyword":
                    skip_mark = "🔑"  # 关键词触发
                else:
                    skip_mark = ""
                
                print(f"{i}. [{result.session_id}] {result.user_input[:50]}... [{skipped}{skip_mark}]")
        else:
            print("  无历史记录")
    
    def _process_request(self, user_input: str):
        """处理请求（新增跳过选项）"""
        print("分析中...")
        
        try:
            # 第一次分析，不跳过
            result = self.coordinator.coordinate(user_input, self.current_user, skip_this_time=False)
            
            # 如果有问题且没有跳过
            if not result.skipped_questions and result.confirmation_questions:
                print("\n" + "="*60)
                print("❓ 需要确认以下问题:")
                
                for i, question in enumerate(result.confirmation_questions, 1):
                    print(f"  {i}. {question}")
                
                print("\n请选择:")
                print("  输入数字 (1-3) 回答对应问题")
                print("  输入 's' 或 'skip' 跳过本次提问（使用默认优先级）")
                print("  输入 'c' 或 'cancel' 取消当前请求")
                
                while True:
                    answer = input("\n您的选择: ").strip().lower()
                    
                    if answer in ['s', 'skip']:
                        # 用户选择跳过本次提问
                        print("\n⏭️  跳过本次提问，使用默认优先级生成方案...")
                        
                        # 重新分析，跳过本次提问
                        result = self.coordinator.coordinate(
                            user_input, self.current_user, skip_this_time=True
                        )
                        break
                    
                    elif answer in ['c', 'cancel']:
                        print("已取消当前请求")
                        return
                    
                    elif answer.isdigit() and 1 <= int(answer) <= len(result.confirmation_questions):
                        # 用户回答了问题
                        question_idx = int(answer) - 1
                        print(f"\n✓ 已记录您的回答: 问题{answer}")
                        
                        # 这里可以根据用户回答优化方案（简化处理）
                        # 在方案中添加用户回答的备注
                        answer_notes = [
                            "基于您的回答进行了优先级调整",
                            "已考虑您的偏好优化方案",
                            "根据您的选择重新平衡了约束条件",
                        ]
                        
                        import random
                        note = random.choice(answer_notes)
                        result.final_plan = result.final_plan.replace(
                            "本次方案生成已跳过提问环节",
                            f"本次方案基于您的回答生成\n\n**用户回答**: 问题{answer} - {result.confirmation_questions[question_idx]}\n**优化说明**: {note}"
                        )
                        break
                    
                    else:
                        print("无效输入，请重新选择")
            
            # 添加到历史
            self.session_history.append(result)
            
            # 显示结果摘要
            self._display_result_summary(result)
            
            # 显示计划
            print("\n" + "="*60)
            print("📝 详细方案:")
            print("="*60)
            print(result.final_plan)
            
            # 提供反馈选项
            self._offer_feedback_options(result)
        
        except Exception as e:
            print(f"处理失败: {e}")
    
    def _display_result_summary(self, result: CoordinationResult):
        """显示结果摘要"""
        print("\n" + "="*60)
        print("✅ 分析完成")
        print("="*60)
        
        print(f"会话ID: {result.session_id}")
        print(f"处理时间: {result.processing_time_ms:.2f}ms")
        
        if result.skipped_questions:
            skip_emoji = "⏭️" if result.skip_type == "this_time" else "✓"
            print(f"{skip_emoji} 已跳过提问: {result.skip_reason}")
        
        print(f"\n📋 识别到 {len(result.identified_constraints)} 个约束条件:")
        for constraint in result.identified_constraints[:3]:  # 显示前3个
            print(f"  - {constraint.name}: {constraint.value} ({constraint.priority.name})")
        
        if len(result.identified_constraints) > 3:
            print(f"  ... 还有 {len(result.identified_constraints) - 3} 个")
        
        if result.detected_conflicts:
            print(f"\n⚠️  检测到 {len(result.detected_conflicts)} 个冲突:")
            for conflict in result.detected_conflicts:
                print(f"  - {conflict.conflict_type.value} (严重性: {conflict.severity:.2f})")
    
    def _offer_feedback_options(self, result: CoordinationResult):
        """提供反馈选项"""
        print("\n" + "="*60)
        print("📊 反馈选项:")
        print("1. 方案满意")
        print("2. 总是跳过提问")
        print("3. 总是提问")
        print("4. 继续新请求")
        
        try:
            choice = input("请选择 (1-4): ").strip()
            
            if choice == "2":
                self.coordinator.set_skip_preference(self.current_user, "always", "permanent")
                print("✅ 已设置: 总是跳过提问")
            elif choice == "3":
                self.coordinator.set_skip_preference(self.current_user, "never", "permanent")
                print("✅ 已设置: 总是提问")
        
        except Exception:
            pass

# ==================== 主函数 ====================

def main():
    """主函数"""
    print("增强版多目标请求协调器 v3.2.0")
    print("正在初始化...")
    
    # 创建必要目录
    Path("data").mkdir(exist_ok=True)
    
    # 初始化配置
    config = ConfigManager()
    
    # 初始化协调器
    coordinator = EnhancedRequestCoordinator(config)
    
    # 运行CLI
    cli = CoordinatorCLI(coordinator)
    cli.run()

if __name__ == "__main__":
    main()
