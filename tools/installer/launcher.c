/* An installed AniForge starts here, on a Mac and on Linux. It runs aniforge.app with the Python that travels with it.
   Nothing may be written beside it: a changed Mac app no longer opens, and an AppImage cannot be changed. So the key
   and the settings go to the user's own folder, through ANIFORGE_HOME (see aniforge/config.py).

   With -DTRY it runs a script instead, with the same Python and the same packages. Only tools/try_app.py uses that. */

#include <Python.h>
#include <limits.h>
#include <string.h>

#ifdef __APPLE__
#include <mach-o/dyld.h>
#define PYTHON_HOME "/Contents/Resources"
#define STEPS_UP 3                 /* AniForge.app/Contents/MacOS/AniForge */
#else
#define PYTHON_HOME "/usr"
#define STEPS_UP 1                 /* AniForge.AppDir/AppRun */
#endif

static void check(PyStatus status)
{
    if (PyStatus_Exception(status))
        Py_ExitStatusException(status);
}

static int find_program(char *program)
{
#ifdef __APPLE__
    char given[PATH_MAX];
    uint32_t size = sizeof given;
    return !_NSGetExecutablePath(given, &size) && realpath(given, program);
#else
    return realpath("/proc/self/exe", program) != NULL;
#endif
}

static void keep_files_outside(void)
{
    char folder[PATH_MAX];
    const char *home = getenv("HOME");
#ifdef __APPLE__
    const char *inside = "Library/Application Support";
#else
    const char *inside = ".local/share", *data = getenv("XDG_DATA_HOME");
    if (data && *data == '/') {
        snprintf(folder, sizeof folder, "%s/AniForge", data);
        setenv("ANIFORGE_HOME", folder, 0);
    }
#endif
    if (home) {
        snprintf(folder, sizeof folder, "%s/%s/AniForge", home, inside);
        setenv("ANIFORGE_HOME", folder, 0);
    }
}

int main(int argc, char **argv)
{
    char program[PATH_MAX], text[PATH_MAX + sizeof PYTHON_HOME];
    if (!find_program(program))
        return 1;
    keep_files_outside();

    PyPreConfig early;
    PyPreConfig_InitIsolatedConfig(&early);
    early.utf8_mode = 1;           /* the Finder starts programs without a language */
    check(Py_PreInitialize(&early));

    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);  /* no PYTHONPATH and no packages of the user's own Python */
    config.write_bytecode = 0;
    strcpy(text, program);
    for (int step = 0; step < STEPS_UP; step++)
        *strrchr(text, '/') = 0;
    strcat(text, PYTHON_HOME);
    check(PyConfig_SetBytesString(&config, &config.home, text));
    check(PyConfig_SetBytesString(&config, &config.executable, program));
#ifdef TRY
    if (argc < 2)
        return 1;
    argc--, argv++;
    check(PyConfig_SetBytesString(&config, &config.run_filename, argv[0]));
#else
    check(PyConfig_SetBytesString(&config, &config.run_module, "aniforge.app"));
#endif
    check(PyConfig_SetBytesArgv(&config, argc, argv));
    check(Py_InitializeFromConfig(&config));
    PyConfig_Clear(&config);
    return Py_RunMain();
}
