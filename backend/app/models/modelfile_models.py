import json
import enum

from typing   import Optional, Any
from sqlmodel import Field,    Column, JSON, Enum, Relationship
from enum     import Enum as PyEnum
from .        import TableBase, SQLModel
from app.models.upload_models import UploadedFile
from app.services.upload_service import FileVolumeMapping, AvaiableFile
from app.core.type_alias import ResultE, Failure

# 定义枚举类型
class ModelType(PyEnum):
    DECISION = "decision"
    GENERATIVE = "generative"

class ModelFramework(PyEnum):
    PYTORCH = "pytorch"
    TENSORFLOW = "tensorflow"
    ONNX = "onnx"
    HUGGINGFACE = "huggingface"
    OTHER = "other"

class SourceType(PyEnum):
    BUILT_IN = "built_in"
    USER_UPLOAD = "user_upload"
    USER_TRAINED = "user_trained"

class ModelStatus(PyEnum):
    AVAILABLE = "available"
    TRAINING = "training"
    DISABLED = "disabled"
    DELETED = "deleted"

class SenarioType(PyEnum):
    FACE       = "face"
    CONTENT    = "content"
    VEHICLE    = "vehicle"
    DRONE      = "drone"
    AUTONOMOUS = "autonomous"

class ModelFileFormat(enum.Enum):
    PT = "pt"
    ONNX = "onnx"
    ZIP = "zip"


class ModelFile(TableBase, table=True):
    # 基本信息
    name: str = Field(max_length=255, nullable=False, description="模型名称")
    description: Optional[str] = Field(default=None, description="模型描述")

    # 模型类型和框架
    type: ModelType = Field(
        sa_column=Column(Enum(ModelType)), 
        description="模型类型: 决策式/生成式"
    )
    framework: ModelFramework = Field(
        sa_column=Column(Enum(ModelFramework)), 
        description="模型框架"
    )
    # 来源类型
    source_type: SourceType = Field(
        sa_column=Column(Enum(SourceType)), 
        description="来源类型"
    )
    # 场景
    scenario_type: SenarioType = Field(
        sa_column=Column(Enum(SenarioType)), 
        description="场景类型"
    )
    # 状态管理
    status: ModelStatus = Field(
        default=ModelStatus.AVAILABLE,
        sa_column=Column(Enum(ModelStatus)),
        description="状态"
    )
    format: ModelFileFormat =  Field(
        sa_column=Column(Enum(ModelFileFormat)),
        description="""
- **onnx**: ONNX模型格式 (最大1GB)
- **pt**: PyTorch模型文件 (最大5GB)
- **zip**: 压缩包格式，可包含多个模型文件 (最大10GB)
        """
    )
    # 版本和标签
    version: str = Field(default="0.0.0", max_length=20, description="版本号")
    tags: list[str] = Field(default=[], sa_column=Column(JSON), description="标签列表")

    # 存储信息
    model_file_id: str = Field(nullable=False, max_length=36, description="file_id", foreign_key="uploaded_file.id")
    # 定义 Relationship
    uploaded_file: Optional[UploadedFile] = Relationship()

    is_latest: bool = Field(default=False, description="是否为最新版本")
    # 训练信息
    training_task_id: Optional[str] = Field(default=None, max_length=64, description="关联的训练任务ID")

    def to_file_volume_mapping(self) -> ResultE[FileVolumeMapping]:
        return ResultE.do(
            FileVolumeMapping(
                file=file,
                container_path=f'/model/{self.name}',
            )
            for file in (
                AvaiableFile.construct_from_db(self.uploaded_file)
                if self.uploaded_file
                else Failure(Exception(f"not loaded {self}"))
            )
        )


class ModelFileComplete(SQLModel):
    file: UploadedFile
    model: ModelFile
