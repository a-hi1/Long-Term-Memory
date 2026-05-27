
import os
import hashlib
import logging
from typing import Dict, Optional, List
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


logger = logging.getLogger(__name__)


@dataclass
class PromptVersion:
    """Represents a version of a prompt."""
    version_id: str
    prompt_type: str
    content: str
    created_at: datetime
    is_active: bool
    checksum: str
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class PromptVersionManager:
    """
    Manages prompt versions.
    
    Provides:
    - Version tracking
    - Checksum verification
    - Rollback support
    - Prompt metadata
    """
    
    def __init__(self, prompts_dir: Optional[str] = None):
        if prompts_dir is None:
            self.prompts_dir = Path(__file__).parent.parent / "prompts"
        else:
            self.prompts_dir = Path(prompts_dir)
        
        self._active_versions: Dict[str, PromptVersion] = {}
        self._version_history: Dict[str, List[PromptVersion]] = {}
        
        self._initialize_from_files()
    
    def _initialize_from_files(self):
        """Initialize from existing prompt files."""
        if not self.prompts_dir.exists():
            logger.warning(f"Prompts directory not found: {self.prompts_dir}")
            return
        
        # Check for v1, v2, etc. directories
        for prompt_file in self.prompts_dir.glob("*.txt"):
            prompt_type = prompt_file.stem
            content = prompt_file.read_text(encoding="utf-8")
            
            version = self._create_version(prompt_type, content, is_active=True)
            self._active_versions[prompt_type] = version
            
            if prompt_type not in self._version_history:
                self._version_history[prompt_type] = []
            self._version_history[prompt_type].append(version)
    
    def _create_version(
        self,
        prompt_type: str,
        content: str,
        is_active: bool = False,
        metadata: Optional[Dict] = None
    ) -> PromptVersion:
        """Create a new prompt version."""
        version_id = self._generate_version_id()
        checksum = self._calculate_checksum(content)
        
        return PromptVersion(
            version_id=version_id,
            prompt_type=prompt_type,
            content=content,
            created_at=datetime.now(timezone.utc),
            is_active=is_active,
            checksum=checksum,
            metadata=metadata or {}
        )
    
    def _generate_version_id(self) -> str:
        """Generate a unique version ID."""
        import uuid
        return f"v{uuid.uuid4().hex[:8]}"
    
    def _calculate_checksum(self, content: str) -> str:
        """Calculate checksum for a prompt."""
        return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]
    
    def get_prompt(self, prompt_type: str, version_id: Optional[str] = None) -> Optional[PromptVersion]:
        """Get a prompt, optionally by version."""
        if version_id is None:
            return self._active_versions.get(prompt_type)
        
        if prompt_type in self._version_history:
            for version in self._version_history[prompt_type]:
                if version.version_id == version_id:
                    return version
        
        return None
    
    def add_version(
        self,
        prompt_type: str,
        content: str,
        make_active: bool = True,
        metadata: Optional[Dict] = None
    ) -> PromptVersion:
        """Add a new version of a prompt."""
        version = self._create_version(prompt_type, content, is_active=make_active, metadata=metadata)
        
        if prompt_type not in self._version_history:
            self._version_history[prompt_type] = []
        
        if make_active:
            # Deactivate previous active version
            if prompt_type in self._active_versions:
                self._active_versions[prompt_type].is_active = False
            self._active_versions[prompt_type] = version
        
        self._version_history[prompt_type].append(version)
        
        logger.info(f"Added version {version.version_id} for prompt {prompt_type}")
        
        return version
    
    def rollback(self, prompt_type: str, version_id: str) -> bool:
        """Rollback to a specific version."""
        version = self.get_prompt(prompt_type, version_id)
        
        if not version:
            logger.warning(f"Version {version_id} not found for {prompt_type}")
            return False
        
        # Make it active
        if prompt_type in self._active_versions:
            self._active_versions[prompt_type].is_active = False
        
        version.is_active = True
        self._active_versions[prompt_type] = version
        
        logger.info(f"Rolled back to version {version_id} for {prompt_type}")
        
        return True
    
    def get_version_history(self, prompt_type: str) -> List[PromptVersion]:
        """Get history of a prompt."""
        return self._version_history.get(prompt_type, [])
    
    def list_prompt_types(self) -> List[str]:
        """List all known prompt types."""
        return list(self._active_versions.keys())
    
    def verify_checksum(self, prompt_type: str, content: str) -> bool:
        """Verify content matches active version's checksum."""
        version = self.get_prompt(prompt_type)
        if not version:
            return False
        
        checksum = self._calculate_checksum(content)
        return checksum == version.checksum


# Global prompt version manager
_prompt_manager = None


def get_prompt_version_manager() -> PromptVersionManager:
    """Get the global prompt version manager."""
    global _prompt_manager
    if _prompt_manager is None:
        _prompt_manager = PromptVersionManager()
    return _prompt_manager
