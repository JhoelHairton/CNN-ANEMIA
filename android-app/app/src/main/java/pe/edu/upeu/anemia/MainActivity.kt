@file:OptIn(ExperimentalMaterial3Api::class)

package pe.edu.upeu.anemia

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.location.LocationManager
import android.net.Uri
import android.os.Bundle
import android.util.Log
import androidx.core.content.FileProvider
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bloodtype
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.CloudUpload
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.LightMode
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.filled.PhotoCamera
import androidx.compose.material.icons.filled.PhotoLibrary
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Science
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Verified
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import pe.edu.upeu.anemia.db.LocalStore
import pe.edu.upeu.anemia.ml.AnemiaClassifier
import pe.edu.upeu.anemia.ml.ImageQuality
import pe.edu.upeu.anemia.net.Auth
import pe.edu.upeu.anemia.net.BackendClient
import pe.edu.upeu.anemia.provenance.KeystoreSigner
import pe.edu.upeu.anemia.provenance.Provenance
import pe.edu.upeu.anemia.provenance.ProvenanceBlock
import pe.edu.upeu.anemia.provenance.ProvenanceRecord
import androidx.compose.foundation.isSystemInDarkTheme
import pe.edu.upeu.anemia.ui.theme.AnemiaAppTheme
import pe.edu.upeu.anemia.ui.theme.Amber50
import pe.edu.upeu.anemia.ui.theme.ThemePrefs
import pe.edu.upeu.anemia.ui.theme.Amber600
import pe.edu.upeu.anemia.ui.theme.Green50
import pe.edu.upeu.anemia.ui.theme.Green600
import pe.edu.upeu.anemia.ui.theme.Red50
import pe.edu.upeu.anemia.ui.theme.Red600

/**
 * App OE5 "en capas": una experiencia LIMPIA para el usuario de salud (capturar → resultado en
 * lenguaje claro + recomendación + disclaimer) con la provenance criptográfica (firma ECDSA P-256
 * en Android Keystore + cadena append-only cifrada + sync offline-first) ocurriendo AUTOMÁTICA e
 * invisiblemente. Los detalles técnicos quedan en un desplegable "auditoría" para la defensa.
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val context = LocalContext.current
            // Modo oscuro manual (toggle, espejo del web). null = primera vez → sigue al sistema.
            val systemDark = isSystemInDarkTheme()
            var dark by remember { mutableStateOf(ThemePrefs.darkOrNull(context) ?: systemDark) }
            AnemiaAppTheme(darkTheme = dark) {
                AppRoot(
                    dark = dark,
                    onToggleDark = {
                        dark = !dark
                        ThemePrefs.setDark(context, dark)
                    },
                )
            }
        }
    }
}

@Composable
private fun AppRoot(dark: Boolean, onToggleDark: () -> Unit) {
    val context = LocalContext.current
    var session by remember { mutableStateOf(Auth.session(context)) }

    // Login requerido para entrar (ADR 0018). Tras el primer login con conexión, la sesión persiste
    // cifrada: el tamizaje funciona offline y el sync adjunta el token.
    if (session == null) {
        LoginScreen(onLoggedIn = { session = Auth.session(context) })
        return
    }

    var tab by rememberSaveable { mutableStateOf(0) }
    var backendUrl by rememberSaveable { mutableStateOf("http://10.0.2.2:8000") }
    Scaffold(
        modifier = Modifier.fillMaxSize(),
        topBar = { AppTopBar(dark = dark, onToggleDark = onToggleDark) },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == 0,
                    onClick = { tab = 0 },
                    icon = { Icon(Icons.Filled.Science, contentDescription = null) },
                    label = { Text("Evaluar") },
                )
                NavigationBarItem(
                    selected = tab == 1,
                    onClick = { tab = 1 },
                    icon = { Icon(Icons.Filled.History, contentDescription = null) },
                    label = { Text("Historial") },
                )
                NavigationBarItem(
                    selected = tab == 2,
                    onClick = { tab = 2 },
                    icon = { Icon(Icons.Filled.Person, contentDescription = null) },
                    label = { Text("Perfil") },
                )
            }
        },
    ) { innerPadding ->
        when (tab) {
            0 -> EvaluateScreen(backendUrl = backendUrl, modifier = Modifier.padding(innerPadding))
            1 -> HistoryScreen(
                backendUrl = backendUrl,
                onBackendUrlChange = { backendUrl = it },
                modifier = Modifier.padding(innerPadding),
            )
            else -> ProfileScreen(
                session = session!!,
                backendUrl = backendUrl,
                onBackendUrlChange = { backendUrl = it },
                onLogout = {
                    Auth.clear(context)
                    session = null
                },
                modifier = Modifier.padding(innerPadding),
            )
        }
    }
}

@Composable
private fun LoginScreen(onLoggedIn: () -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var username by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var backendUrl by rememberSaveable { mutableStateOf("http://10.0.2.2:8000") }
    var showServer by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(28.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Spacer(Modifier.height(36.dp))
        Box(
            modifier = Modifier.size(64.dp).clip(RoundedCornerShape(18.dp)).background(MaterialTheme.colorScheme.primary),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Filled.Bloodtype, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimary, modifier = Modifier.size(32.dp))
        }
        Spacer(Modifier.height(16.dp))
        Text("Anemia Conjuntival", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
        Text(
            "Plataforma de tamizaje + provenance",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(28.dp))

        error?.let {
            Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(bottom = 8.dp))
        }

        OutlinedTextField(
            value = username,
            onValueChange = { username = it },
            label = { Text("Usuario") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        Spacer(Modifier.height(12.dp))
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("Contraseña") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
            modifier = Modifier.fillMaxWidth(),
        )

        TextButton(onClick = { showServer = !showServer }) {
            Text(if (showServer) "Ocultar servidor" else "Configurar servidor")
        }
        if (showServer) {
            OutlinedTextField(
                value = backendUrl,
                onValueChange = { backendUrl = it },
                label = { Text("Servidor (emulador: 10.0.2.2)") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
        }

        Spacer(Modifier.height(16.dp))
        Button(
            onClick = {
                busy = true
                error = null
                scope.launch {
                    try {
                        val res = withContext(Dispatchers.IO) {
                            BackendClient.login(backendUrl.trim(), username.trim(), password)
                        }
                        Auth.save(context, res.token, res.username, res.fullName, res.role)
                        onLoggedIn()
                    } catch (e: Exception) {
                        error = "No se pudo ingresar. Verifica usuario/contraseña y conexión."
                    } finally {
                        busy = false
                    }
                }
            },
            enabled = !busy && username.isNotBlank() && password.isNotBlank(),
            modifier = Modifier.fillMaxWidth(),
        ) {
            if (busy) {
                CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                Spacer(Modifier.width(8.dp))
                Text("Ingresando…")
            } else {
                Text("Ingresar")
            }
        }
        Spacer(Modifier.height(10.dp))
        Text(
            "Acceso por defecto: admin / admin123",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun ProfileScreen(
    session: Auth.Session,
    backendUrl: String,
    onBackendUrlChange: (String) -> Unit,
    onLogout: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        SectionCard(title = "Perfil", icon = Icons.Filled.Person) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(
                    modifier = Modifier.size(48.dp).clip(RoundedCornerShape(24.dp)).background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Filled.Person, contentDescription = null, tint = MaterialTheme.colorScheme.onPrimaryContainer)
                }
                Spacer(Modifier.width(12.dp))
                Column {
                    Text(
                        session.fullName.ifBlank { session.username },
                        fontWeight = FontWeight.Bold,
                        style = MaterialTheme.typography.titleMedium,
                    )
                    Text(
                        "@${session.username} · ${session.role}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        SectionCard(title = "Configuración", icon = Icons.Filled.CloudUpload) {
            OutlinedTextField(
                value = backendUrl,
                onValueChange = onBackendUrlChange,
                label = { Text("Servidor (emulador: 10.0.2.2)") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Text(
                "La sincronización usa tu sesión (token). Si caduca, vuelve a iniciar sesión con conexión.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        Button(
            onClick = onLogout,
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.buttonColors(
                containerColor = MaterialTheme.colorScheme.errorContainer,
                contentColor = MaterialTheme.colorScheme.onErrorContainer,
            ),
        ) {
            Text("Cerrar sesión")
        }
    }
}

@Composable
private fun AppTopBar(dark: Boolean, onToggleDark: () -> Unit) {
    CenterAlignedTopAppBar(
        title = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.Bloodtype, contentDescription = null, modifier = Modifier.size(22.dp))
                Spacer(Modifier.width(8.dp))
                Text("Anemia Conjuntival", fontWeight = FontWeight.Bold)
            }
        },
        actions = {
            IconButton(onClick = onToggleDark) {
                Icon(
                    if (dark) Icons.Filled.LightMode else Icons.Filled.DarkMode,
                    contentDescription = if (dark) "Modo claro" else "Modo oscuro",
                )
            }
        },
        colors = TopAppBarDefaults.centerAlignedTopAppBarColors(
            containerColor = MaterialTheme.colorScheme.primary,
            titleContentColor = MaterialTheme.colorScheme.onPrimary,
            actionIconContentColor = MaterialTheme.colorScheme.onPrimary,
        ),
    )
}

// =====================================================================
// Pantalla EVALUAR (capa usuario): capturar -> analizar -> resultado claro.
// Firma + guardado + sync ocurren automáticamente al obtener el resultado.
// =====================================================================
@Composable
private fun EvaluateScreen(backendUrl: String, modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    val classifier = remember { runCatching { AnemiaClassifier(context) }.getOrNull() }
    DisposableEffect(Unit) { onDispose { classifier?.close() } }

    var image by remember { mutableStateOf<Bitmap?>(null) }
    var imageBytes by remember { mutableStateOf<ByteArray?>(null) }
    var quality by remember { mutableStateOf<ImageQuality.Report?>(null) }
    var lastResult by remember { mutableStateOf<AnemiaClassifier.Result?>(null) }
    var running by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf<String?>(null) }
    var techInfo by remember { mutableStateOf<String?>(null) }
    var signed by remember { mutableStateOf<SignedInfo?>(null) }
    var gps by remember { mutableStateOf<Pair<Double, Double>?>(null) }
    var caseCode by remember { mutableStateOf("") } // código de caso anónimo (OPCIONAL)
    var dni by remember { mutableStateOf("") } // PII OPCIONAL (vacío = anónimo)
    var patientName by remember { mutableStateOf("") }
    var consent by remember { mutableStateOf(false) } // consentimiento del cuidador para registrar PII (Ley 29733/CEI)
    // Consentimiento explícito y SEPARADO para la ubicación (A16/Ley 29733). Por defecto DESACTIVADO:
    // el GPS NO se captura al abrir; solo si el usuario activa esta casilla y concede el permiso.
    var locationConsent by remember { mutableStateOf(false) }

    // Ubicación aproximada (best-effort) para geolocalizar el tamizaje (alimenta el mapa epidemiológico).
    // Se solicita SOLO bajo consentimiento explícito (sin auto-captura al abrir la pantalla) y se
    // almacena/transmite con precisión REDUCIDA (~distrito) para evitar re-identificar a un menor.
    val locationPermLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) gps = lastLocation(context)?.let { coarseLocation(it) }
        else locationConsent = false // sin permiso no hay ubicación; revertir el consentimiento
    }

    // Captura por cámara a ARCHIVO (FileProvider): se conservan los bytes ORIGINALES del JPEG para que
    // image_sha256 sea reproducible (espejo de sha256_file de Python), a diferencia del thumbnail.
    var captureUri by remember { mutableStateOf<Uri?>(null) }
    val cameraLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { ok ->
        val uri = captureUri
        if (ok && uri != null) {
            val bytes = runCatching { context.contentResolver.openInputStream(uri)?.use { it.readBytes() } }.getOrNull()
            imageBytes = bytes // bytes ORIGINALES del archivo -> imageSha256 reproducible (ADR 0003/0004)
            val bm = bytes?.let { decodeSampledBitmap(it) }
            image = bm
            quality = bm?.let { ImageQuality.assess(it) }
            lastResult = null; status = null; techInfo = null; signed = null
        }
    }
    val pickLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) {
            // Bytes ORIGINALES del archivo -> imageSha256 reproducible vs sha256_file de Python (ADR 0003/0004)
            val bytes = runCatching { context.contentResolver.openInputStream(uri)?.use { it.readBytes() } }.getOrNull()
            imageBytes = bytes
            val bm = bytes?.let { decodeSampledBitmap(it) }
            image = bm
            quality = bm?.let { ImageQuality.assess(it) }
            lastResult = null; status = null; techInfo = null; signed = null
        }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text(
            "Tamizaje no invasivo de anemia a partir de una foto de la conjuntiva.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        SectionCard(title = "Imagen conjuntival", icon = Icons.Filled.Bloodtype) {
            val current = image
            if (current != null) {
                Image(
                    bitmap = current.asImageBitmap(),
                    contentDescription = "Imagen conjuntival seleccionada",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxWidth().height(200.dp).clip(RoundedCornerShape(14.dp)),
                )
            } else {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(150.dp)
                        .clip(RoundedCornerShape(14.dp))
                        .background(MaterialTheme.colorScheme.surfaceVariant),
                    contentAlignment = Alignment.Center,
                ) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Filled.Bloodtype, contentDescription = null, tint = MaterialTheme.colorScheme.outline, modifier = Modifier.size(34.dp))
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "Tira hacia abajo el párpado inferior y encuadra la conjuntiva con buena luz.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            quality?.let { q ->
                if (!q.ok) {
                    Surface(color = Amber50, shape = RoundedCornerShape(10.dp), modifier = Modifier.fillMaxWidth()) {
                        Row(modifier = Modifier.padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Filled.Warning, contentDescription = null, tint = Amber600, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text(q.message ?: "", style = MaterialTheme.typography.bodySmall, color = Amber600)
                        }
                    }
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Button(
                    onClick = {
                        val uri = runCatching { newCaptureUri(context) }.getOrNull()
                        if (uri != null) {
                            captureUri = uri
                            cameraLauncher.launch(uri)
                        }
                    },
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(Icons.Filled.PhotoCamera, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Tomar foto")
                }
                OutlinedButton(
                    onClick = { pickLauncher.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) },
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(Icons.Filled.PhotoLibrary, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Elegir")
                }
            }

            if (image != null) {
                Button(
                    onClick = {
                        val bmp = image; val bytes = imageBytes
                        if (bmp != null && bytes != null && classifier != null) {
                            running = true; status = null; techInfo = null
                            scope.launch {
                                val r = withContext(Dispatchers.Default) { classifier.classify(bmp) }
                                lastResult = r
                                if (r != null) {
                                    // Provenance AUTOMÁTICA: firmar + guardar (local cifrado), luego sync best-effort.
                                    status = "Protegiendo registro…"
                                    val info = runCatching {
                                        // PII (DNI/nombre) solo se adjunta CON consentimiento del cuidador (Ley 29733/CEI).
                                        // La ubicación requiere su PROPIO consentimiento explícito (locationConsent) y SOLO
                                        // se guarda con precisión reducida (~distrito); nunca se captura ni adjunta de forma
                                        // automática. Así el mapa epidemiológico funciona sin geolocalizar a un menor (A16).
                                        val gpsForRecord = if (locationConsent) gps else null
                                        signAndSave(
                                            context, r, bytes, gpsForRecord, caseCode.ifBlank { null },
                                            if (consent) dni.ifBlank { null } else null,
                                            if (consent) patientName.ifBlank { null } else null,
                                        )
                                    }.onFailure { if (BuildConfig.DEBUG) Log.e("Anemia", "signAndSave falló", it) }.getOrNull()
                                    if (info != null) {
                                        signed = info
                                        techInfo = buildTechInfo(info)
                                        status = "Sincronizando…"
                                        runCatching { autoSync(context, backendUrl) }.onFailure { if (BuildConfig.DEBUG) Log.w("Anemia", "autoSync falló", it) }
                                        val c = withContext(Dispatchers.IO) { runCatching { LocalStore.counts(context) }.getOrNull() }
                                        status = if ((c?.pending ?: 1) == 0) "Registro protegido y sincronizado."
                                        else "Registro protegido. Sincronización pendiente (ver Historial)."
                                    } else {
                                        status = "No se pudo proteger el registro."
                                    }
                                }
                                running = false
                            }
                        }
                    },
                    enabled = classifier != null && !running,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    if (running) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(Modifier.width(8.dp))
                        Text("Analizando…")
                    } else {
                        Icon(Icons.Filled.PlayArrow, contentDescription = null, modifier = Modifier.size(20.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Analizar")
                    }
                }
            }
        }

        lastResult?.let { ResultCard(it) }

        if (techInfo != null) {
            ProvenanceStatusCard(status = status, techInfo = techInfo!!)
        }

        if (signed != null && lastResult != null) {
            val s = signed!!
            val res = lastResult!!
            // El comprobante solo incluye ubicación (aproximada) si hubo consentimiento de ubicación.
            val gpsForShare = if (locationConsent) gps else null
            OutlinedButton(onClick = { shareComprobante(context, res, s, gpsForShare) }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Filled.Share, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text("Compartir comprobante de derivación")
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.Place, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(14.dp))
                Spacer(Modifier.width(6.dp))
                Text(
                    if (gpsForShare != null) "Ubicación aproximada incluida (precisión reducida ~distrito)."
                    else "Sin ubicación (registro anónimo a nivel geográfico).",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        ContextCard(
            caseCode = caseCode, onCaseCodeChange = { caseCode = it },
            dni = dni, onDniChange = { dni = it.filter { c -> c.isDigit() } },
            patientName = patientName, onPatientNameChange = { patientName = it },
            consent = consent, onConsentChange = { consent = it },
        )

        LocationConsentCard(
            enabled = locationConsent,
            hasFix = gps != null,
            onToggle = { wants ->
                if (wants) {
                    locationConsent = true
                    if (hasLocationPermission(context)) gps = lastLocation(context)?.let { coarseLocation(it) }
                    else locationPermLauncher.launch(Manifest.permission.ACCESS_COARSE_LOCATION)
                } else {
                    locationConsent = false
                    gps = null // al retirar el consentimiento, se descarta la ubicación en memoria
                }
            },
        )

        if (classifier == null) {
            Text(
                "Modelo no cargado. Verifica mobilenet_v3_small_rgb_fp16.tflite en app/src/main/assets/.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.error,
            )
        }
    }
}

// =====================================================================
// Pantalla HISTORIAL (capa usuario): evaluaciones previas + reintento de sync.
// =====================================================================
@Composable
private fun HistoryScreen(
    backendUrl: String,
    onBackendUrlChange: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var items by remember { mutableStateOf<List<LocalStore.HistoryItem>>(emptyList()) }
    var counts by remember { mutableStateOf<LocalStore.Counts?>(null) }
    var syncing by remember { mutableStateOf(false) }
    var refreshTick by remember { mutableStateOf(0) }

    LaunchedEffect(refreshTick) {
        items = withContext(Dispatchers.IO) { runCatching { LocalStore.history(context) }.getOrElse { emptyList() } }
        counts = withContext(Dispatchers.IO) { runCatching { LocalStore.counts(context) }.getOrNull() }
    }

    Column(
        modifier = modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        val total = counts?.total ?: 0
        val pending = counts?.pending ?: 0
        Text("Historial de evaluaciones", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        Text(
            "$total registro(s) protegido(s) · $pending pendiente(s) de sincronizar.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

        if (pending > 0) {
            SectionCard(title = "Sincronización", icon = Icons.Filled.CloudUpload) {
                OutlinedTextField(
                    value = backendUrl,
                    onValueChange = onBackendUrlChange,
                    label = { Text("Servidor (emulador: 10.0.2.2)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Button(
                    onClick = {
                        syncing = true
                        scope.launch {
                            runCatching { autoSync(context, backendUrl) }
                            refreshTick++
                            syncing = false
                        }
                    },
                    enabled = !syncing,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    if (syncing) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                        Spacer(Modifier.width(8.dp))
                        Text("Sincronizando…")
                    } else {
                        Icon(Icons.Filled.CloudUpload, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Sincronizar pendientes ($pending)")
                    }
                }
            }
        }

        if (items.isEmpty()) {
            Box(modifier = Modifier.fillMaxWidth().padding(top = 40.dp), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Filled.History, contentDescription = null, tint = MaterialTheme.colorScheme.outline, modifier = Modifier.size(40.dp))
                    Spacer(Modifier.height(8.dp))
                    Text("Aún no hay evaluaciones.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        } else {
            items.forEach { HistoryRow(it) }
        }
    }
}

@Composable
private fun HistoryRow(item: LocalStore.HistoryItem) {
    val anemic = item.prediction == "anemia"
    val fg = if (anemic) Red600 else Green600
    val bg = if (anemic) Red50 else Green50
    val pct = (item.probability.toFloatOrNull() ?: 0f) * 100
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(14.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier.size(40.dp).clip(RoundedCornerShape(10.dp)).background(bg),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    if (anemic) Icons.Filled.Bloodtype else Icons.Filled.CheckCircle,
                    contentDescription = null, tint = fg, modifier = Modifier.size(20.dp),
                )
            }
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    (if (anemic) "Posible anemia" else "Sin signos de anemia") + "  ·  %.0f%%".format(pct),
                    fontWeight = FontWeight.SemiBold,
                    style = MaterialTheme.typography.bodyMedium,
                )
                Text(
                    item.createdAt.replace("T", " ").take(16),
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            if (item.synced) {
                Icon(Icons.Filled.CheckCircle, contentDescription = "Sincronizado", tint = Green600, modifier = Modifier.size(18.dp))
            } else {
                Icon(Icons.Filled.CloudUpload, contentDescription = "Pendiente", tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(18.dp))
            }
        }
    }
}

// =====================================================================
// Componentes de presentación
// =====================================================================

/** Tarjeta de sección con encabezado (ícono + título). */
@Composable
private fun SectionCard(
    title: String,
    icon: ImageVector,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
                Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            }
            content()
        }
    }
}

/** Semáforo clínico: NORMAL (verde) · INCIERTO (ámbar, baja confianza) · ANEMIA (rojo). */
private enum class ResultZone { NORMAL, INCIERTO, ANEMIA }

/** Banda de incertidumbre: si la probabilidad está cerca del umbral (0.4–0.6) el resultado es poco
 *  confiable y se recomienda repetir; fuera de esa banda, se respeta la decisión del modelo. */
private fun zoneOf(result: AnemiaClassifier.Result): ResultZone = when {
    result.probability in 0.4f..0.6f -> ResultZone.INCIERTO
    result.isAnemic -> ResultZone.ANEMIA
    else -> ResultZone.NORMAL
}

/** Resultado clínico tipo semáforo + probabilidad + barra de confianza + recomendación + disclaimer. */
@Composable
private fun ResultCard(result: AnemiaClassifier.Result) {
    val zone = zoneOf(result)
    val bg = when (zone) { ResultZone.ANEMIA -> Red50; ResultZone.NORMAL -> Green50; ResultZone.INCIERTO -> Amber50 }
    val fg = when (zone) { ResultZone.ANEMIA -> Red600; ResultZone.NORMAL -> Green600; ResultZone.INCIERTO -> Amber600 }
    val icon = when (zone) {
        ResultZone.ANEMIA -> Icons.Filled.Bloodtype
        ResultZone.NORMAL -> Icons.Filled.CheckCircle
        ResultZone.INCIERTO -> Icons.Filled.Warning
    }
    val title = when (zone) {
        ResultZone.ANEMIA -> "Posible anemia"
        ResultZone.NORMAL -> "Sin signos de anemia"
        ResultZone.INCIERTO -> "Resultado incierto"
    }
    val rec = when (zone) {
        ResultZone.ANEMIA -> "Recomendación: derivar al establecimiento de salud para confirmación con dosaje de hemoglobina."
        ResultZone.NORMAL -> "Recomendación: continuar con los controles regulares según norma."
        ResultZone.INCIERTO -> "Confianza baja: repite la foto con buena luz y enfoque antes de decidir."
    }
    val fraction = result.probability.coerceIn(0f, 1f)
    val pctTxt = "%.0f".format(result.probability * 100)
    // Anuncio para TalkBack: el resultado completo en una sola lectura (accesibilidad).
    val announce = "$title. Probabilidad de anemia $pctTxt por ciento. $rec"
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .semantics(mergeDescendants = true) { contentDescription = announce },
        colors = CardDefaults.cardColors(containerColor = bg),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(icon, contentDescription = null, tint = fg, modifier = Modifier.size(24.dp))
                Spacer(Modifier.width(8.dp))
                Text(title, color = fg, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.weight(1f))
                Text("${result.latencyMs} ms", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelMedium)
            }
            Text(
                "Probabilidad de anemia: %.1f%%".format(result.probability * 100),
                color = MaterialTheme.colorScheme.onSurface,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Box(
                modifier = Modifier.fillMaxWidth().height(10.dp).clip(RoundedCornerShape(5.dp)).background(Color.White),
            ) {
                Box(modifier = Modifier.fillMaxWidth(fraction).height(10.dp).clip(RoundedCornerShape(5.dp)).background(fg))
            }
            Text(rec, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurface)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.Info, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(15.dp))
                Spacer(Modifier.width(6.dp))
                Text(
                    "Tamizaje asistido por IA. No constituye diagnóstico médico.",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

/** Estado de trazabilidad (lenguaje de usuario) + detalles criptográficos desplegables (auditoría). */
@Composable
private fun ProvenanceStatusCard(status: String?, techInfo: String) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Filled.Verified, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(8.dp))
                Text(
                    status ?: "Registro protegido",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                )
            }
            ExpandableTechDetails(techInfo)
        }
    }
}

@Composable
private fun ExpandableTechDetails(info: String) {
    var expanded by remember { mutableStateOf(false) }
    Column {
        Row(
            modifier = Modifier.fillMaxWidth().clickable { expanded = !expanded }.padding(vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(Icons.Filled.Lock, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(15.dp))
            Spacer(Modifier.width(6.dp))
            Text(
                "Detalles técnicos (auditoría)",
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(Modifier.weight(1f))
            Icon(
                if (expanded) Icons.Filled.ExpandLess else Icons.Filled.ExpandMore,
                contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (expanded) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(10.dp),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(
                    info,
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

/** Contexto clínico opcional (no afecta el resultado: modelo solo-imagen, OE3). */
@Composable
private fun ContextCard(
    caseCode: String,
    onCaseCodeChange: (String) -> Unit,
    dni: String,
    onDniChange: (String) -> Unit,
    patientName: String,
    onPatientNameChange: (String) -> Unit,
    consent: Boolean,
    onConsentChange: (Boolean) -> Unit,
) {
    var ageText by remember { mutableStateOf("") }
    var gender by remember { mutableStateOf<String?>(null) }
    SectionCard(title = "Datos del paciente (opcional)", icon = Icons.Filled.Person) {
        OutlinedTextField(
            value = patientName,
            onValueChange = onPatientNameChange,
            label = { Text("Nombre del paciente") },
            placeholder = { Text("Opcional — si lo dejas vacío, queda anónimo") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = dni,
            onValueChange = onDniChange,
            label = { Text("DNI") },
            placeholder = { Text("Opcional") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = caseCode,
            onValueChange = onCaseCodeChange,
            label = { Text("Código de caso (anónimo)") },
            placeholder = { Text("Opcional") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = ageText,
            onValueChange = { ageText = it.filter { c -> c.isDigit() } },
            label = { Text("Edad (meses)") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            singleLine = true,
            modifier = Modifier.fillMaxWidth(),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Sexo:")
            listOf("M", "F").forEach { g ->
                if (gender == g) Button(onClick = { gender = g }) { Text(g) }
                else OutlinedButton(onClick = { gender = g }) { Text(g) }
            }
        }
        // Consentimiento obligatorio para registrar PII (aparece solo si se ingresó nombre o DNI).
        if (dni.isNotBlank() || patientName.isNotBlank()) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Checkbox(checked = consent, onCheckedChange = onConsentChange)
                Spacer(Modifier.width(4.dp))
                Text(
                    "Cuento con el consentimiento informado del cuidador para registrar estos datos.",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
            }
            if (!consent) {
                Text(
                    "Sin marcar la casilla, el registro se guardará ANÓNIMO (no se enviarán nombre ni DNI).",
                    style = MaterialTheme.typography.labelSmall,
                    color = Amber600,
                )
            }
        }
        Text(
            "Todo opcional. Si lo dejas vacío, el registro queda ANÓNIMO. El DNI de menores solo " +
                "debe registrarse con consentimiento del cuidador (Ley 29733 / CEI).",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/**
 * Consentimiento EXPLÍCITO y separado para adjuntar la ubicación (A16 / Ley 29733).
 *
 * Por defecto está DESACTIVADO: la app no captura GPS al abrir. Solo si el usuario marca esta casilla
 * (y concede el permiso del sistema) se obtiene una ubicación con precisión REDUCIDA (~distrito), que
 * alimenta el mapa epidemiológico sin geolocalizar individualmente a un menor.
 */
@Composable
private fun LocationConsentCard(
    enabled: Boolean,
    hasFix: Boolean,
    onToggle: (Boolean) -> Unit,
) {
    SectionCard(title = "Ubicación (opcional)", icon = Icons.Filled.Place) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = enabled, onCheckedChange = onToggle)
            Spacer(Modifier.width(4.dp))
            Text(
                "Adjuntar la ubicación aproximada de este tamizaje (para el mapa epidemiológico).",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
        }
        Text(
            if (enabled && hasFix)
                "Ubicación obtenida con precisión reducida (~distrito). No identifica a la persona."
            else if (enabled)
                "Esperando ubicación… concede el permiso del sistema. Se guardará con precisión reducida."
            else
                "Desactivado: no se captura ni se guarda ubicación. El registro queda anónimo a nivel geográfico.",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

// =====================================================================
// Lógica (fuera de la UI): provenance automática + sync.
// =====================================================================

private data class SignedInfo(val block: ProvenanceBlock, val verified: Boolean, val pem: String)

/** Firma (ECDSA P-256, Keystore) el resultado y lo guarda en la cadena local cifrada (append-only). */
private suspend fun signAndSave(
    context: Context,
    result: AnemiaClassifier.Result,
    bytes: ByteArray,
    gps: Pair<Double, Double>?,
    caseCode: String?,
    dni: String?,
    patientName: String?,
): SignedInfo =
    withContext(Dispatchers.Default) {
        val kp = KeystoreSigner.getOrCreateKeyPair()
        val record = ProvenanceRecord(
            recordId = Provenance.newRecordId(),
            deviceId = Provenance.deviceId(context),
            timestamp = Provenance.utcNowIso(),
            imageSha256 = Provenance.imageSha256(bytes),
            modelId = Provenance.MODEL_ID,
            modelSha256 = Provenance.modelSha256(context, AnemiaClassifier.MODEL_ASSET),
            prediction = if (result.isAnemic) "anemia" else "normal",
            probability = Provenance.probabilityString(result.probability),
        )
        val tip = runCatching { LocalStore.nextChainTip(context) }
            .getOrElse { LocalStore.ChainTip(0, Provenance.GENESIS_HASH) }
        val block = Provenance.buildBlock(
            tip.nextIndex, tip.prevHash, record, kp.private, gps?.first, gps?.second, caseCode, dni, patientName,
        )
        val verified = KeystoreSigner.verifyHex(
            kp.public, block.signature, Provenance.blockMessage(tip.nextIndex, tip.prevHash, record),
        )
        LocalStore.saveBlock(context, block)
        SignedInfo(block, verified, KeystoreSigner.publicKeyPem(kp.public))
    }

/** Sync best-effort: enrola el device y envía los bloques pendientes en orden; marca los aceptados. */
private suspend fun autoSync(context: Context, baseUrl: String): BackendClient.SyncSummary =
    withContext(Dispatchers.IO) {
        val token = Auth.token(context) ?: throw IllegalStateException("sesión no iniciada")
        val pending = LocalStore.pendingBlocks(context).map { it.blockHash to it.json }
        val kp = KeystoreSigner.getOrCreateKeyPair()
        val pem = KeystoreSigner.publicKeyPem(kp.public)
        val deviceId = Provenance.deviceId(context)
        val summary = BackendClient.syncPending(baseUrl.trim(), deviceId, pem, pending, token)
        summary.accepted.forEach { LocalStore.markSynced(context, it) }
        summary
    }

private fun buildTechInfo(info: SignedInfo): String = buildString {
    appendLine("device_id: ${info.block.record.deviceId}")
    appendLine("block_hash: ${info.block.blockHash}")
    appendLine("firma DER: ${info.block.signature.take(32)}... (${info.block.signature.length / 2} bytes)")
    appendLine("verificacion local: ${if (info.verified) "OK" else "FALLO"}")
    append("pubkey (enrolar): ${info.pem.lines().getOrElse(1) { "" }.take(40)}...")
}

private fun hasLocationPermission(context: Context): Boolean =
    context.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED

/** Última ubicación conocida (best-effort); null si no hay permiso/proveedor disponible. */
private fun lastLocation(context: Context): Pair<Double, Double>? = runCatching {
    val lm = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
    for (p in listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER, LocationManager.PASSIVE_PROVIDER)) {
        if (lm.isProviderEnabled(p)) {
            val loc = lm.getLastKnownLocation(p)
            if (loc != null) return@runCatching loc.latitude to loc.longitude
        }
    }
    null
}.getOrNull()

/**
 * Minimización de datos (A16 / Ley 29733): reduce la precisión de la coordenada a 2 decimales
 * (~1.1 km, granularidad de distrito) ANTES de guardarla/transmitirla. Suficiente para vigilancia
 * epidemiológica por zona, pero insuficiente para geolocalizar a un menor en una posta concreta.
 */
private const val GPS_DECIMALS = 2
private fun coarseLocation(loc: Pair<Double, Double>): Pair<Double, Double> {
    val factor = Math.pow(10.0, GPS_DECIMALS.toDouble())
    val lat = Math.round(loc.first * factor) / factor
    val lng = Math.round(loc.second * factor) / factor
    return lat to lng
}

/** Comparte un comprobante de derivación (texto) vía Intent del sistema (WhatsApp, correo, etc.). */
private fun shareComprobante(
    context: Context,
    result: AnemiaClassifier.Result,
    info: SignedInfo,
    gps: Pair<Double, Double>?,
) {
    val pct = "%.0f".format(result.probability * 100)
    val anemic = result.isAnemic
    val text = buildString {
        appendLine("COMPROBANTE DE TAMIZAJE DE ANEMIA (no invasivo)")
        appendLine("Resultado: " + if (anemic) "POSIBLE ANEMIA" else "SIN SIGNOS DE ANEMIA")
        appendLine("Probabilidad de anemia: $pct%")
        appendLine("Fecha (UTC): ${info.block.record.timestamp}")
        // Ubicacion APROXIMADA (precision reducida ~distrito) y solo si hubo consentimiento (A16).
        gps?.let { appendLine("Ubicacion aproximada: ${"%.2f".format(it.first)}, ${"%.2f".format(it.second)}") }
        appendLine(
            "Recomendacion: " + if (anemic) "Derivar al establecimiento de salud para dosaje de hemoglobina."
            else "Continuar con controles regulares."
        )
        appendLine("Verificacion (provenance): ${info.block.blockHash.take(24)}...")
        appendLine("Tamizaje asistido por IA. No constituye diagnostico medico.")
    }
    runCatching {
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, text)
        }
        context.startActivity(Intent.createChooser(intent, "Compartir comprobante"))
    }
}

// =====================================================================
// Utilidades de imagen
// =====================================================================

/**
 * Decodifica un Bitmap downsampleado (para mostrar/inferir) desde los bytes ORIGINALES del archivo.
 * Los bytes crudos se conservan aparte para `imageSha256` (reproducible vs `sha256_file` de Python).
 */
private fun decodeSampledBitmap(bytes: ByteArray, maxDim: Int = 1280): Bitmap? =
    runCatching {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        var sample = 1
        while (bounds.outWidth / sample > maxDim || bounds.outHeight / sample > maxDim) sample *= 2
        val opts = BitmapFactory.Options().apply { inSampleSize = sample }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
    }.getOrNull()

/**
 * Crea un `content://` (vía FileProvider) hacia un archivo nuevo en cache/captures donde la cámara
 * escribirá la foto a TAMAÑO COMPLETO. Luego se leen los bytes ORIGINALES de ese archivo para calcular
 * `image_sha256` de forma reproducible (espejo de `sha256_file` de Python, ADR 0003/0004), igual que el
 * flujo de galería. Sustituye al thumbnail re-encodeado, que rompía la garantía de provenance.
 */
private fun newCaptureUri(context: Context): Uri {
    val dir = File(context.cacheDir, "captures").apply { mkdirs() }
    val file = File(dir, "capture_${System.currentTimeMillis()}.jpg")
    return FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
}

@Preview(showBackground = true)
@Composable
private fun EvaluatePreview() {
    AnemiaAppTheme { EvaluateScreen(backendUrl = "http://10.0.2.2:8000") }
}
