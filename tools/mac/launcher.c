/* The Mac app starts here. It runs aniforge.app with the Python that travels inside the app.
   Nothing may be written inside the app, because a changed app no longer opens. So the key and
   the settings go to the user's Library, through ANIFORGE_HOME (see aniforge/config.py). */

#include <Python.h>
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>

static void check(PyStatus status)
{
    if (PyStatus_Exception(status))
        Py_ExitStatusException(status);
}

int main(int argc, char **argv)
{
    char given[PATH_MAX], program[PATH_MAX], contents[PATH_MAX], text[PATH_MAX];
    uint32_t size = sizeof given;
    if (_NSGetExecutablePath(given, &size) || !realpath(given, program))
        return 1;
    dirname_r(program, text);      /* AniForge.app/Contents/MacOS */
    dirname_r(text, contents);     /* AniForge.app/Contents */

    if (getenv("HOME")) {
        snprintf(text, sizeof text, "%s/Library/Application Support/AniForge", getenv("HOME"));
        setenv("ANIFORGE_HOME", text, 0);
    }

    PyPreConfig early;
    PyPreConfig_InitIsolatedConfig(&early);
    early.utf8_mode = 1;           /* the Finder starts programs without a language */
    check(Py_PreInitialize(&early));

    PyConfig config;
    PyConfig_InitIsolatedConfig(&config);  /* no PYTHONPATH and no packages of the user's own Python */
    config.write_bytecode = 0;
    snprintf(text, sizeof text, "%s/Resources", contents);
    check(PyConfig_SetBytesString(&config, &config.home, text));
    check(PyConfig_SetBytesString(&config, &config.executable, program));
    check(PyConfig_SetBytesString(&config, &config.run_module, "aniforge.app"));
    check(PyConfig_SetBytesArgv(&config, argc, argv));
    check(Py_InitializeFromConfig(&config));
    PyConfig_Clear(&config);
    return Py_RunMain();
}
