# La Hidrocalida Print Service v2.0

Servicio de impresión térmica POS escrito en Go.  
**System Designed by Valta Operative**

## Requisitos

- Windows 10/11
- Impresora Easytime SP-POS891ED (o cualquier impresora térmica 80mm) instalada via USB con driver genérico Windows

## Instalación rápida

1. Copiar `go-print-service.exe` y `config.yaml` al PC de punto de venta
2. Editar `config.yaml` con el nombre exacto de la impresora:
   - Ir a **Inicio → Dispositivos e impresoras**
   - Copiar el nombre exacto de la impresora térmica al campo `printer.name`
3. Abrir **CMD como Administrador** y ejecutar:

```batch
go-print-service.exe install
net start LaHidrocalidaPrint
```

4. Verificar: `sc query LaHidrocalidaPrint` → debe decir `STATE: 4 RUNNING`

## Comandos del servicio

```batch
go-print-service.exe install    # Instalar como Windows Service
go-print-service.exe start      # Iniciar
go-print-service.exe stop       # Detener
go-print-service.exe restart    # Reiniciar
go-print-service.exe uninstall  # Desinstalar
```

## Probar sin instalar (modo consola)

```batch
# En CMD normal:
go-print-service.exe

# En otra ventana:
curl http://localhost:3001/health
curl -X POST http://localhost:3001/test
```

## Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado del servicio |
| POST | `/print` | Imprimir ticket (ver JSON en "Integración con el backend") |
| POST | `/test` | Ticket de prueba físico |
| GET | `/printers` | Listar impresoras instaladas en Windows |

## Compilar desde Linux

```bash
cd apps/go-print-service
make build-windows   # genera go-print-service.exe
```

## Logs

El archivo `print-service.log` se crea en el mismo directorio que el `.exe`.

## Integración con el backend

El backend llama directo a este servicio por HTTP, sin WebSocket de por medio: cuando un pedido pasa a `cuenta_solicitada`, `apps/backend/app/routers/pedidos.py` (función `print_ticket_automatic`) hace `POST http://localhost:3001/print` con el JSON del ticket (timeout 5s, no bloquea si el servicio está caído).

```json
{
  "numero_display": "042",
  "mesa": "23",
  "nombre_cliente": "Juan Pérez",
  "articulos": [...],
  "total": 360.00
}
```

`dedup.ttl_seconds` en `config.yaml` (default 60s) evita imprimir el mismo ticket dos veces si el backend reintenta la llamada.

## Solución de problemas

- **No imprime:** `sc query LaHidrocalidaPrint` debe decir `STATE: 4 RUNNING`. Si no, `net start LaHidrocalidaPrint`.
- **Servicio no arranca:** revisar `print-service.log` junto al `.exe`; validar que `printer.name` en `config.yaml` coincide exacto con el nombre en Windows (`Dispositivos e impresoras`).
- **Ticket duplicado o repetido:** comportamiento esperado fuera del TTL de `dedup.ttl_seconds`; dentro del TTL el servicio lo bloquea a propósito.
- **Verificación rápida:** `curl http://localhost:3001/health` y `curl -X POST http://localhost:3001/test` para un ticket físico de prueba.
