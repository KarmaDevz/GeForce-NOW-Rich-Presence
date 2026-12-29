# 🔑 Instrucciones para obtener la Cookie de Steam (`steamLoginSecure`)

Configurar tu cookie de Steam es **opcional**. Permite que **GeForce NOW Rich Presence** muestre en Discord información en tiempo real de tus partidas de Steam (estado en partida, salas/lobbies y tamaño de grupo).

---

## 💡 ¿Para qué usarlo?

Sin la cookie de Steam, Discord muestra únicamente que estás jugando a un título y el tiempo de partida. Al configurar `steamLoginSecure`, la aplicación consulta tu estado enriquecido de Steam en tiempo real para añadir detalles de la partida (por ejemplo: modo de juego, mapa, estado en menú o sala y número de jugadores en tu grupo).

| Sin cookie (`sincookie.png`) | Con cookie (`concookie.png`) |
| :---: | :---: |
| ![Estado en Discord sin cookie de Steam](assets/sincookie.png) | ![Estado en Discord con cookie de Steam](assets/concookie.png) |
| Muestra solo el juego y el tiempo transcurrido. | Añade detalles de partida y tamaño del grupo desde Steam. |

---

## ⚠️ ¿Por qué debe copiarse manualmente?

Los navegadores modernos basados en Chromium (Chrome, Edge, Brave, Opera) cifran las cookies usando **App-Bound Encryption (`v20`)**, impidiendo que programas externos las lean automáticamente del perfil del navegador. Copiarla manualmente desde las Herramientas de Desarrollador tarda menos de un minuto y es el método más seguro.

---

## 📋 Paso a paso en Chrome, Microsoft Edge, Brave u Opera

1. Abre tu navegador y entra a **[https://steamcommunity.com](https://steamcommunity.com)**.
2. Inicia sesión en tu cuenta de Steam si aún no lo has hecho.

<!-- Imagen de referencia opcional: guarda la captura en assets/steam_cookie_login.png y descomenta la siguiente línea -->
<!-- ![Iniciar sesión en Steam Community](assets/steam_cookie_login.png) -->

3. Presiona la tecla **`F12`** (o haz clic derecho en cualquier parte de la página y elige **Inspeccionar**).
4. En el panel que se abre:
   - Ve a la pestaña **Aplicación** (*Application* en inglés). Si no la ves, pulsa el botón **`>>`** en la barra superior del inspector.
   - En el menú izquierdo, despliega **Almacenamiento → Cookies** (*Storage → Cookies*).
   - Selecciona **`https://steamcommunity.com`**.

<!-- Imagen de referencia opcional: guarda la captura en assets/steam_cookie_devtools.png y descomenta la siguiente línea -->
<!-- ![Pestaña Application y Cookies en DevTools](assets/steam_cookie_devtools.png) -->

5. En la tabla de la derecha, busca la fila llamada **`steamLoginSecure`**.
6. Haz doble clic sobre su campo **Valor** (*Cookie Value*) y cópialo (**`Ctrl + C`**).

<!-- Imagen de referencia opcional: guarda la captura en assets/steam_cookie_value.png y descomenta la siguiente línea -->
<!-- ![Copiar el valor de steamLoginSecure](assets/steam_cookie_value.png) -->

```text
Ejemplo de formato válido:
76561198xxxxxxxx%7C%7CeyAidG9rZW4iOiAi...
```

---

## 🦊 Paso a paso en Mozilla Firefox

1. Entra a **[https://steamcommunity.com](https://steamcommunity.com)** con tu sesión iniciada.
2. Presiona **`F12`** para abrir las Herramientas de Desarrollador.
3. Ve a la pestaña **Almacenamiento** (*Storage*).
4. En la barra lateral izquierda despliega **Cookies** y selecciona **`https://steamcommunity.com`**.
5. Busca **`steamLoginSecure`** y copia su **Valor**.

---

## 💾 Cómo guardarla en la aplicación

1. Pega el valor copiado en el cuadro de texto de **Configuración de Cookie de Steam** y haz clic en **OK**.
2. La aplicación validará la cookie contra Steam y la guardará automáticamente en tu archivo `.env` (`STEAM_COOKIE`).
3. Para **eliminar** la cookie guardada en cualquier momento, borra el texto del cuadro y pulsa **OK**.

---

## 🛠️ Solución de problemas

- **"La cookie introducida es inválida o ha expirado"**:
  - Asegúrate de haber copiado el **valor** completo de `steamLoginSecure` (no el nombre de la cookie ni otra fila como `sessionid`).
  - Verifica que iniciaste sesión en `steamcommunity.com` (no solo en `store.steampowered.com`).
  - Si cerraste sesión en Steam en el navegador, la cookie caduca y debes volver a copiar la nueva.
- **Privacidad**: Nunca compartas el valor de `steamLoginSecure` con otras personas; equivale a una sesión activa de tu cuenta de Steam Community.
