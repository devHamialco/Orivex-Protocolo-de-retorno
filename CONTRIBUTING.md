# Guía y Política de Contribuciones — ORIVEX

Gracias por tu interés en contribuir a **ORIVEX**. Este documento establece cómo colaborar en el proyecto y cómo se respetan los derechos y el reconocimiento de cada colaborador.

## 1. Licencia de las contribuciones

ORIVEX se distribuye públicamente bajo la licencia **PolyForm Noncommercial License 1.0.0** ([LICENSE](LICENSE)).

- Al enviar una contribución (código, arte, audio, pruebas o documentación) mediante *Pull Request* o cualquier otro medio aceptado, declaras que eres autor original del aporte (o que cuentas con los permisos necesarios) y que lo pones a disposición del proyecto bajo los mismos términos de **PolyForm Noncommercial 1.0.0**.
- **Conservas la autoría y el crédito** sobre tus aportaciones.

## 2. Uso comercial futuro y participación de colaboradores

ORIVEX es actualmente un proyecto **no comercial**. Sin embargo, si en el futuro la titular del proyecto decide comercializar el juego o lanzar una versión comercial:

1. **Respeto a las aportaciones:** ninguna contribución realizada por terceros bajo esta licencia no comercial será incorporada a una explotación comercial sin el **consentimiento previo y por escrito** del colaborador correspondiente.
2. **Acuerdo de participación:** antes de comercializar cualquier versión que incluya aportaciones externas, se contactará al colaborador para acordar de forma transparente y por escrito las condiciones de reconocimiento y/o el **porcentaje de participación** correspondiente a su contribución.
3. Si no se alcanzara un acuerdo con un colaborador, sus aportaciones específicas serán excluidas o reemplazadas en la versión comercial, manteniéndose intactas en la versión no comercial con su crédito correspondiente.

## 3. Cómo colaborar

1. Haz un *fork* del repositorio y crea una rama descriptiva para tu cambio.
2. Mantén la separación de capas (`src/orivex/domain/`, `presentation/`, `infrastructure/`) y comentarios en español.
3. Ejecuta la suite de pruebas antes de abrir un *Pull Request*:
   ```bash
   $env:PYTHONPATH="src"; python -m unittest discover -s tests -p "test_*.py" -v
   ```
4. Describe claramente el propósito de tu cambio en el *Pull Request*.
