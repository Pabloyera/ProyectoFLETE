# F.L.E.T.E. (Facilitador Logístico Eléctrico Transportador de Equipo)

Sistema de Teleoperación para Minería Subterránea basado en LEGO Spike Prime.

## Descripción del Proyecto

F.L.E.T.E. es un proyecto de ingeniería desarrollado en la Universidad de Tarapacá (Arica, Chile) para la asignatura de Proyecto I.

El sistema consiste en una aplicación de escritorio desarrollada en Python que permite la teleoperación de baja latencia de un robot LEGO Spike Prime. El objetivo es simular faenas de transporte de mineral en minería subterránea, priorizando la seguridad del operador mediante el control remoto y la gestión eficiente de la tracción.

## Características Principales

* **Arquitectura Cliente-Servidor Asíncrona:** Implementación multihilo (threading) que separa la interfaz gráfica de la lógica de comunicación Bluetooth, garantizando una interfaz fluida y sin bloqueos.
* **Control Híbrido Redundante:** Operación mediante interfaz gráfica (GUI Tkinter) o teclado físico (WASD).
* **Caja de Cambios Virtual:** Gestión de potencia por software con 3 marchas dinámicas (Lenta, Normal y Sport).
* **Algoritmo Anti-Lag:** Lógica de evaluación de estado y filtrado de redundancia para evitar la saturación del buffer Bluetooth.
* **Firmware Reactivo:** Código MicroPython inyectado en el Hub con lectura no bloqueante para tiempos de respuesta inmediatos.

## Requisitos del Sistema

Hardware:
* Kit LEGO Education SPIKE Prime (Hub + Motores).
* Ordenador con Bluetooth 4.0 o superior (BLE).

Software:
* Sistema Operativo: Windows 10 / 11.
* Python 3.9 o superior.

## Instalación y Despliegue

1. Clonar el repositorio:
   git clone https://github.com/Pabloyera/ProyectoFLETE.git
   cd ProyectoFLETE

2. Instalar dependencias:
   El proyecto requiere librerías para la comunicación BLE y la interfaz gráfica.
   pip install bleak pybricksdev tk

3. Encender el Robot:
   Asegúrese de que el Hub LEGO Spike Prime esté encendido y con el Bluetooth habilitado.

4. Ejecutar la aplicación:
   python Robot.py

## Manual de Usuario

### 1. Establecimiento de Conexión

Una vez abierta la interfaz de usuario:

1. Haga clic en el botón "CONECTAR" situado en la esquina superior derecha.
2. Observe el indicador de estado y las luces del Robot:
   - Estado Naranja / Luz Naranja en el Hub: Buscando dispositivo e inyectando código.
   - Estado Verde (ONLINE) / Luz Verde en el Hub: Conexión exitosa. Sistema listo.
3. Espere el mensaje en la consola: "LISTO! MODO COMPETENCIA".

### 2. Controles de Operación

El sistema cuenta con un mapeo de teclas optimizado para el control manual:

| Tecla | Acción | Descripción |
| :--- | :--- | :--- |
| W | Avanzar | Mueve el robot hacia adelante. |
| S | Retroceder | Mueve el robot hacia atrás. |
| A / D | Dirección | Gira las ruedas delanteras a Izquierda/Derecha. |
| Espacio | Bocina | Emite una señal acústica de advertencia. |
| Shift | Subir Marcha | Aumenta la velocidad límite. |
| Ctrl | Bajar Marcha | Disminuye la velocidad para mayor precisión. |
| Q / E | Curvas Rápidas | Macro: Gira y avanza simultáneamente. |
| Z / C | Curvas Atrás | Macro: Gira y retrocede simultáneamente. |

Nota de Seguridad: El sistema cuenta con Frenado Automático. Si suelta las teclas de movimiento, el robot detendrá los motores inmediatamente.

## Estructura del Proyecto

* Robot.py: Archivo principal. Contiene la interfaz gráfica (Tkinter), el gestor de hilos y el código MicroPython.
* README.md: Documentación del proyecto.

## Autores y Créditos

Proyecto desarrollado por el Grupo 10 de Ingeniería Civil en Computación e Informática, Universidad de Tarapacá.

* Jefe de Proyecto: Martin Acevedo Tudela
* Programador: Pablo Andia Lopéz
* Diseñador: Felipe Diaz Araos
* Documentador: Edynson Tola Fernandez
* Ensamblador: José Yampara Yampara

Universidad de Tarapacá - Arica, Chile - 2025
