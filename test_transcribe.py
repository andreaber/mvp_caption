#!/usr/bin/env python3
"""
Script para probar el flujo completo de transcripción del MVP Caption

Este test valida los 3 endpoints principales:
1. /api/transcribe - Transcripción de MP4 a SRT
2. /api/burn - Quemado de subtítulos en video
3. /api/download - Descarga del video final

Funciona tanto con el servicio real de AssemblyAI como con el mock para testing.
"""
import requests
import time
import os
from pathlib import Path

def test_transcribe():
    """Prueba el endpoint de transcripción"""
    print("🎬 Probando flujo completo de transcripción...")
    
    # Verificar que el servidor esté corriendo
    try:
        health = requests.get("http://127.0.0.1:8080/health")
        print(f"✅ Servidor funcionando: {health.json()}")
    except Exception as e:
        print(f"❌ Error: Servidor no disponible - {e}")
        return
    
    # Verificar que el archivo existe
    video_file = Path("demo.mp4")
    if not video_file.exists():
        print(f"❌ Error: No se encuentra el archivo {video_file}")
        return
    
    print(f"📁 Archivo encontrado: {video_file} ({video_file.stat().st_size} bytes)")
    
    # Transcribir el video
    print("🔄 Enviando archivo para transcripción...")
    
    try:
        with open(video_file, 'rb') as f:
            files = {
                'file': (video_file.name, f, 'video/mp4')
            }
            response = requests.post(
                "http://127.0.0.1:8080/api/transcribe", 
                files=files,
                timeout=300  # 5 minutos timeout
            )
        
        print(f"📊 Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Transcripción exitosa!")
            print(f"   📄 MP4 generado: {result.get('input_mp4')}")
            print(f"   📝 SRT generado: {result.get('srt_file')}")
            print(f"   🆔 ID transcripción: {result.get('transcript_id')}")
            
            # Verificar archivos en workdir
            workdir = Path("workdir")
            if workdir.exists():
                files_created = list(workdir.glob("*"))
                print(f"📂 Archivos en workdir: {len(files_created)}")
                for file in files_created:
                    print(f"   - {file.name}")
            
            return result
        else:
            print(f"❌ Error en transcripción: {response.status_code}")
            try:
                error_detail = response.json()
                print(f"   Detalle: {error_detail}")
            except:
                print(f"   Respuesta: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error durante la transcripción: {e}")
        return None

def test_burn(transcribe_result):
    """Prueba el endpoint de quemado de subtítulos"""
    if not transcribe_result:
        print("⏭️  Saltando prueba de burn (no hay resultado de transcripción)")
        return
    
    print("\n🔥 Probando quemado de subtítulos...")
    
    burn_data = {
        "input_mp4": transcribe_result.get("input_mp4"),
        "srt_file": transcribe_result.get("srt_file"),
        "fontsize": 16,
        "margin_v": 20
    }
    
    try:
        response = requests.post(
            "http://127.0.0.1:8080/api/burn",
            json=burn_data,
            timeout=120  # 2 minutos timeout
        )
        
        print(f"📊 Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Quemado exitoso!")
            print(f"   🎬 Video final: {result.get('output_mp4')}")
            return result
        else:
            print(f"❌ Error en burn: {response.status_code}")
            try:
                error_detail = response.json()
                print(f"   Detalle: {error_detail}")
            except:
                print(f"   Respuesta: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Error durante el burn: {e}")
        return None

def test_download(burn_result):
    """Prueba el endpoint de descarga"""
    if not burn_result:
        print("⏭️  Saltando prueba de descarga (no hay resultado de burn)")
        return
    
    print("\n⬇️  Probando descarga de archivo...")
    
    filename = burn_result.get("output_mp4")
    if not filename:
        print("❌ No hay archivo para descargar")
        return
    
    try:
        response = requests.get(
            f"http://127.0.0.1:8080/api/download/{filename}",
            timeout=60
        )
        
        print(f"📊 Status: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ Descarga exitosa!")
            print(f"   📦 Tamaño: {len(response.content)} bytes")
            print(f"   📁 Content-Type: {response.headers.get('content-type')}")
            return True
        else:
            print(f"❌ Error en descarga: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Error durante la descarga: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Iniciando prueba completa del MVP Caption...")
    print("=" * 50)
    
    # Paso 1: Transcribir
    transcribe_result = test_transcribe()
    
    # Paso 2: Quemar subtítulos
    burn_result = test_burn(transcribe_result)
    
    # Paso 3: Descargar
    download_success = test_download(burn_result)
    
    print("\n" + "=" * 50)
    print("📋 Resumen de la prueba:")
    print(f"   🎬 Transcripción: {'✅' if transcribe_result else '❌'}")
    print(f"   🔥 Burn: {'✅' if burn_result else '❌'}")
    print(f"   ⬇️  Descarga: {'✅' if download_success else '❌'}")
    
    if transcribe_result and burn_result and download_success:
        print("\n🎉 ¡Flujo completo exitoso! El MVP funciona perfectamente.")
    else:
        print("\n⚠️  Algunas pruebas fallaron. Revisar logs arriba.")