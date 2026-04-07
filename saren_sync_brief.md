# Saren Sync — Brief para Claude Code

## Contexto general

Se necesita una aplicación de escritorio `.exe` para Windows que automatice la sincronización de código entre dos repositorios Git locales y suba los cambios al remote `saren` con una identidad Git diferente a la del desarrollador principal.

---

## Problema que resuelve

El desarrollador trabaja con dos remotes en su entorno local:

| Remote | URL | Usuario |
|--------|-----|---------|
| `origin` | `http://gitlab.ks2-tech.com/dev-castellana-ts/ge/backend-ge.git` | `dtoro` |
| `saren` | `http://gitlab.saren.gob.ve/gd/gd-backend.git` | `dev11` |

El repositorio `origin` es el repo de trabajo diario con el usuario `dtoro`. El repositorio `saren` pertenece a un cliente externo (SAREN, institución gubernamental venezolana) y requiere que los commits se suban con el usuario `dev11` y credenciales distintas.

El flujo manual que se quiere automatizar es:
1. Detectar qué archivos cambiaron entre el proyecto origen y el proyecto destino (comparación por hash MD5, **no** por git status)
2. Copiar solo los archivos diferentes al proyecto destino
3. En el proyecto destino configurar `user.name=dev11` y `user.email` correspondiente
4. Hacer commit con mensaje automático: `pase a cliente dev - DD/MM/YYYY HH:mm`
5. Hacer push al remote `saren` en la rama indicada

---

## Estructura de carpetas

```
Proyecto origen (trabajo diario):
D:\_trabajo\dtoro\Escritorio\project_claude\backend-ge

Proyecto destino (repo cliente saren):
D:\_trabajo\dtoro\Escritorio\saren\backend-ge-cliente\gd-backend
```

El proyecto destino ya tiene `.git` inicializado y el remote `saren` configurado.

---

## Aplicación requerida

### Tecnología
- **Python** con interfaz gráfica **tkinter**
- Compilado a `.exe` con **PyInstaller** (`--onefile --windowed`)
- Portable: debe funcionar en otros equipos Windows que tengan Git instalado

### Configuración guardada
La app guarda su configuración en:
```
C:\Users\<usuario>\.saren_sync_config.json
```

Campos configurables desde la UI:
- Ruta origen (botón examinar)
- Ruta destino (botón examinar)
- Usuario Git (`dev11`)
- Correo Git (`dev11@saren.gob.ve`)
- Contraseña HTTP (se incrusta en la URL del remote al hacer push)
- Nombre del remote (`saren`)
- Carpetas a ignorar en la comparación (separadas por coma)

### Pantallas / tabs

**Tab 1 — Configuración**
- Formulario con todos los campos mencionados arriba
- Botón "Guardar configuración"

**Tab 2 — Sincronizar**
- Campo para indicar la rama destino + botón "Detectar rama actual"
- Log tipo consola (fondo oscuro, texto de colores) que muestra el progreso
- Botón **"Comparar proyectos"**: muestra qué archivos son `[MOD]` o `[NEW]` sin hacer nada
- Botón **"Sincronizar y subir"**: ejecuta el flujo completo con confirmación previa
- Barra de estado inferior con el resultado

### Lógica de comparación
- Recorre todos los archivos del proyecto origen recursivamente
- Ignora las carpetas configuradas (`.git`, `node_modules`, etc.)
- Compara cada archivo con su equivalente en destino usando **hash MD5**
- Clasifica como `[MOD]` si existe en ambos pero el contenido difiere
- Clasifica como `[NEW]` si solo existe en origen

### Flujo de sincronización
```
1. get_diff(source, target, ignore)        → lista de archivos a copiar
2. shutil.copy2(src, dst)                  → copia archivo por archivo
3. git config user.name  "dev11"           → en el repo destino
4. git config user.email "dev11@saren.gob.ve"
5. git remote set-url saren http://dev11:<password>@gitlab.saren.gob.ve/...
6. git add .
7. git commit -m "pase a cliente dev - DD/MM/YYYY HH:mm"
8. git push saren <rama>
```

### Mensaje de commit
Siempre autogenerado, no editable por el usuario:
```
pase a cliente dev - 07/01/2026 14:35
```

---

## Mejoras pendientes / lo que Claude Code debe implementar

- [ ] La ventana debe tener un **ícono** (`.ico`) personalizado
- [ ] Al compilar con PyInstaller debe incluir el ícono: `--icon=icon.ico`
- [ ] Agregar un botón **"Abrir carpeta destino"** que abra el explorador de Windows en la ruta del proyecto destino
- [ ] Mostrar un **resumen final** al terminar la sincronización: cuántos archivos `[MOD]`, cuántos `[NEW]`, rama, usuario y hora
- [ ] Manejar el caso donde el proyecto destino **no tiene commits previos** (primer push: `git push --set-upstream saren <rama>`)
- [ ] Validar que las rutas configuradas **existan** antes de ejecutar cualquier operación
- [ ] El campo contraseña debe tener un **botón mostrar/ocultar** (ojo)
- [ ] Agregar un `build.bat` que instale dependencias y compile el `.exe` automáticamente

---

## Archivos del proyecto

| Archivo | Descripción |
|---------|-------------|
| `saren_sync.py` | Código fuente principal (Python + tkinter) |
| `build.bat` | Script para compilar el `.exe` con PyInstaller |
| `icon.ico` | Ícono de la aplicación (pendiente) |

---

## Notas importantes

- El usuario `dtoro` y sus credenciales **nunca** deben aparecer en los commits que van al remote `saren`
- La configuración del `user.name` y `user.email` se aplica **solo** en el repo destino (sin `--global`)
- La contraseña se incrusta temporalmente en la URL del remote para el push HTTP y no se debe loggear en la consola visible
- El proyecto origen (`backend-ge`) **no se toca**: no se hace ningún commit ni push en él