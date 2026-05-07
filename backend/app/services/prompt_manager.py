"""
프롬프트 관리자 모듈

Claim별 검증 질문 생성을 위한 프롬프트를 관리합니다.
"""
import logging
import yaml
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)


class PromptManager:
    """
    프롬프트 관리자
    
    YAML 기반 모듈 지침과 마크다운 프롬프트 템플릿을 관리합니다.
    """
    
    def __init__(self, root_dir: str = "prompts/verification_questions"):
        """
        초기화
        
        Args:
            root_dir: 프롬프트 파일이 있는 디렉토리 (app/prompts 기준 상대 경로)
        """
        # 프롬프트 디렉토리 경로 계산
        current_file = Path(__file__).resolve()
        # backend/app/services/prompt_manager.py -> backend/app
        app_dir = current_file.parent.parent
        self.root_dir = app_dir / root_dir
        self.modules = self._load_yaml("modules.yaml")
        self.fallback_messages = self._load_fallback_messages()
    
    def get_system_prompt(self) -> str:
        """
        시스템 프롬프트 로드
        
        Returns:
            시스템 프롬프트 문자열
        """
        return self._get_file_content("system_prompt.md")
    
    def _load_yaml(self, relative_path: str) -> Dict[str, Any]:
        """
        YAML 파일 로드
        
        Args:
            relative_path: root_dir 기준 상대 경로
        
        Returns:
            YAML 파싱 결과 딕셔너리
        """
        path = self.root_dir / relative_path
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            logger.warning(f"YAML 파일을 찾을 수 없습니다: {path}")
            return {}
        except yaml.YAMLError as e:
            logger.error(f"YAML 파싱 오류 ({path}): {str(e)}")
            return {}
    
    def _get_file_content(self, relative_path: str) -> str:
        """
        텍스트 파일 내용 읽기
        
        Args:
            relative_path: root_dir 기준 상대 경로
        
        Returns:
            파일 내용 문자열
        """
        path = self.root_dir / relative_path
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except FileNotFoundError:
            return ""
    
    def _load_fallback_messages(self) -> Dict[str, str]:
        """
        지침이 없을 때 사용할 메시지 로드
        
        Returns:
            메시지 딕셔너리
        """
        content = self._get_file_content("fallback_messages.md")
        if not content:
            logger.warning("fallback_messages.md 파일이 비어있거나 로드할 수 없습니다.")
            return {}
        
        messages = {}
        current_key = None
        
        for line in content.split('\n'):
            line = line.strip()
            if not line:
                continue
            
            # ## 키이름 형식에서 키 추출
            if line.startswith('## '):
                current_key = line[3:].strip()
                continue
            
            # 주석 라인 무시
            if line.startswith('#'):
                continue
            
            # 키와 내용이 모두 있으면 메시지 저장
            if current_key and line:
                if current_key in messages:
                    messages[current_key] += " " + line
                else:
                    messages[current_key] = line
        
        return messages
    
    def build_prompt(self, claim_data: Dict[str, Any]) -> str:
        """
        Claim 데이터를 기반으로 프롬프트 생성
        
        Args:
            claim_data: Claim 정보 딕셔너리
                - claim_id: Claim ID
                - claim_type: Claim 타입 (MOTIVATION, CAPABILITY, etc.)
                - sub_type: Claim 하위 타입 (ACTION, RESULT, etc.)
                - raw_text: Claim 원문
        
        Returns:
            완성된 프롬프트 문자열
        """
        claim_id = claim_data.get('claim_id', '')
        claim_type = claim_data.get('claim_type', 'PROJECT_EXPERIENCE')
        sub_type = claim_data.get('sub_type', 'MIXED')
        raw_text = claim_data.get('raw_text', '')
        
        base = self._get_file_content("base_template.md")
        
        # 모듈 지침 구성
        module_instructions = ""
        
        for q_no in ["Q1", "Q2", "Q3"]:
            module_instructions += f"\n### [{q_no} 단계 지침]\n"
            
            # YAML 구조 탐색: Q_NO -> CLAIM_TYPE -> SUB_TYPE
            q_data = self.modules.get(q_no, {})
            type_data = q_data.get(claim_type, {})
            instr_data = type_data.get(sub_type, {})
            
            if not instr_data:
                no_msg = self.fallback_messages.get(
                    "no_instruction_message",
                    f"지침: 해당 조합({claim_type} + {sub_type})에 대한 생성 지침이 없습니다."
                ).format(claim_type=claim_type, sub_type=sub_type)
                no_action = self.fallback_messages.get(
                    "no_instruction_action",
                    "Action: `validation`을 `false`로 설정하고 질문을 생성하지 마십시오."
                )
                module_instructions += f"- {no_msg}\n"
                module_instructions += f"- {no_action}\n"
            else:
                instruction = instr_data.get("instruction", "")
                template = instr_data.get("template", "")
                condition = instr_data.get("condition", "")
                
                if condition:
                    module_instructions += f"- 조건: {condition}\n"
                module_instructions += f"- 목표: {instruction}\n"
                module_instructions += f"- 템플릿: \"{template}\"\n"
        
        return base.format(
            claim_id=claim_id,
            claim_type=claim_type,
            sub_type=sub_type,
            raw_text=raw_text,
            MODULE_INSTRUCTIONS=module_instructions
        )

