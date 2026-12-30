# файл 3.1/3
# 3.1/3
# нижняя граница числовых настроек
from django.core.validators import MinValueValidator
# поля модели и TextChoices
from django.db import models
# переводимые подписи
from django.utils.translation import gettext_lazy as _

# pk единственной записи настроек
DEFAULT_SINGLETON_INSTANCE_ID = 1


# Модель из одной записи: save() всегда пишет в pk=1
class AbstractSingletonModel(models.Model):
    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        """
        Always save as the first and only model
        """
        self.pk = DEFAULT_SINGLETON_INSTANCE_ID
        super().save(*args, **kwargs)


class OutputTypeChoices(models.TextChoices):
    """
    Matches to --output-type
    """

    PDF = ("pdf", _("pdf"))
    PDF_A = ("pdfa", _("pdfa"))
    PDF_A1 = ("pdfa-1", _("pdfa-1"))
    PDF_A2 = ("pdfa-2", _("pdfa-2"))
    PDF_A3 = ("pdfa-3", _("pdfa-3"))


class ModeChoices(models.TextChoices):
    """
    Matches to --skip-text, --redo-ocr, --force-ocr
    and our own custom setting
    """

    AUTO = ("auto", _("auto"))
    FORCE = ("force", _("force"))
    REDO = ("redo", _("redo"))
    OFF = ("off", _("off"))


class ArchiveFileGenerationChoices(models.TextChoices):
    """
    Settings to control creation of an archive PDF file
    """

    AUTO = ("auto", _("auto"))
    ALWAYS = ("always", _("always"))
    NEVER = ("never", _("never"))


class CleanChoices(models.TextChoices):
    """
    Matches to --clean, --clean-final
    """

    CLEAN = ("clean", _("clean"))
    FINAL = ("clean-final", _("clean-final"))
    NONE = ("none", _("none"))


class ColorConvertChoices(models.TextChoices):
    """
    Refer to the Ghostscript documentation for valid options
    """

    UNCHANGED = ("LeaveColorUnchanged", _("LeaveColorUnchanged"))
    RGB = ("RGB", _("RGB"))
    INDEPENDENT = ("UseDeviceIndependentColor", _("UseDeviceIndependentColor"))
    GRAY = ("Gray", _("Gray"))
    CMYK = ("CMYK", _("CMYK"))


# 3.1/3
# 3.2/2
class RemoteOCREngine(models.TextChoices):
    """
    Matches to PAPERLESS_REMOTE_OCR_ENGINE
    """

    AZURE_AI = ("azureai", _("Azure AI Document Intelligence"))


class RemoteOCRMode(models.TextChoices):
    """
    Matches to PAPERLESS_REMOTE_OCR_MODE
    """

    ALWAYS = ("always", _("All supported documents"))
    WORKFLOW_ONLY = ("workflow_only", _("Only when a workflow enables it"))
# 3.2/2
# 3.1/3


# Настройки из базы; читает paperless/config.py (BaseConfig._get_config_instance)
class ApplicationConfiguration(AbstractSingletonModel):
    """
    Settings which are common across more than 1 parser
    """

    output_type = models.CharField(
        verbose_name=_("Sets the output PDF type"),
        null=True,
        blank=True,
        max_length=8,
        choices=OutputTypeChoices.choices,
    )

    """
    Settings for the Tesseract based OCR parser
    """

    pages = models.PositiveSmallIntegerField(
        verbose_name=_("Do OCR from page 1 to this value"),
        null=True,
        validators=[MinValueValidator(1)],
    )

    language = models.CharField(
        verbose_name=_("Do OCR using these languages"),
        null=True,
        blank=True,
        max_length=32,
    )

    mode = models.CharField(
        verbose_name=_("Sets the OCR mode"),
        null=True,
        blank=True,
        max_length=16,
        choices=ModeChoices.choices,
    )

    archive_file_generation = models.CharField(
        verbose_name=_("Controls archive file generation"),
        null=True,
        blank=True,
        max_length=8,
        choices=ArchiveFileGenerationChoices.choices,
    )

    image_dpi = models.PositiveSmallIntegerField(
        verbose_name=_("Sets image DPI fallback value"),
        null=True,
        validators=[MinValueValidator(1)],
    )

    # Can't call it clean, that's a model method
    unpaper_clean = models.CharField(
        verbose_name=_("Controls the unpaper cleaning"),
        null=True,
        blank=True,
        max_length=16,
        choices=CleanChoices.choices,
    )

    deskew = models.BooleanField(verbose_name=_("Enables deskew"), null=True)

    rotate_pages = models.BooleanField(
        verbose_name=_("Enables page rotation"),
        null=True,
    )

    rotate_pages_threshold = models.FloatField(
        verbose_name=_("Sets the threshold for rotation of pages"),
        null=True,
        validators=[MinValueValidator(0.0)],
    )

    max_image_pixels = models.FloatField(
        verbose_name=_("Sets the maximum image size for decompression"),
        null=True,
        validators=[MinValueValidator(0.0)],
    )

    color_conversion_strategy = models.CharField(
        verbose_name=_("Sets the Ghostscript color conversion strategy"),
        blank=True,
        null=True,
        max_length=32,
        choices=ColorConvertChoices.choices,
    )

    user_args = models.JSONField(
        verbose_name=_("Adds additional user arguments for OCRMyPDF"),
        null=True,
    )

    # 3.1/3
    # 3.2/2
    """
    Settings for the remote OCR parser
    """

    # PAPERLESS_REMOTE_OCR_ENGINE
    remote_ocr_engine = models.CharField(
        verbose_name=_("Sets the remote OCR engine"),
        blank=True,
        null=True,
        max_length=32,
        choices=RemoteOCREngine.choices,
    )

    # PAPERLESS_REMOTE_OCR_API_KEY
    remote_ocr_api_key = models.CharField(
        verbose_name=_("Sets the remote OCR API key"),
        blank=True,
        null=True,
        max_length=1024,
    )

    # PAPERLESS_REMOTE_OCR_ENDPOINT
    remote_ocr_endpoint = models.CharField(
        verbose_name=_("Sets the remote OCR endpoint"),
        blank=True,
        null=True,
        max_length=256,
    )

    # PAPERLESS_REMOTE_OCR_MODE
    remote_ocr_mode = models.CharField(
        verbose_name=_("Sets which documents are sent to the remote OCR engine"),
        blank=True,
        null=True,
        max_length=32,
        choices=RemoteOCRMode.choices,
    )
    # 3.2/2
    # 3.1/3

    class Meta:
        verbose_name = _("paperless application settings")

    def __str__(self) -> str:  # pragma: no cover
        return "ApplicationConfiguration"
# 3.1/3
